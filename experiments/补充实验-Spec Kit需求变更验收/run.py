"""Run the requirement-change pair with identical source, tests and pytest feedback."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
INITIAL = HERE.parent / "补充实验-Spec Kit首次开发验收"
RESULTS = HERE / "results"
WORK = Path.home() / "WorkBuddy" / "speckit-change-exp15"
previous = runpy.run_path(str(INITIAL / "run.py"))
load, save, invoke, fingerprints, run_command, pytest_score = (
    previous[name] for name in ("load", "save", "invoke", "fingerprints", "run_command", "pytest_score"))
invoke.__globals__.update(WORK=WORK, RESULTS=RESULTS)
TASKS = load(HERE / "changes.json")
FEATURE, BASELINE, STATUS, IGNORE, RULES, PRODUCT, SCAFFOLD = (
    previous[name] for name in ("FEATURE", "BASELINE", "STATUS", "IGNORE", "RULES", "PRODUCT", "SCAFFOLD"))
PAIRS = [(task, arm) for task in TASKS for arm in ("A", "B")]
PRIVATE_TOTAL = {"stock": (6, 2), "events": (5, 2), "tickets": (5, 2)}


def private(tree: Path, task: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="speckit-change-oracle-") as tmp:
        test = Path(tmp) / "test_oracle.py"
        shutil.copy2(HERE / "reviewer" / f"test_{task}.py", test)
        result = pytest_score(tree, [str(test)])
    change_count, regression_count = PRIVATE_TOTAL[task]
    if result.get("total") != change_count + regression_count:
        return {"change": 0, "change_total": change_count, "regression": 0,
                "regression_total": regression_count, "graded": False, "error": result}
    failures = result["failed"]
    return {
        "change": change_count - sum(name.startswith("test_change_") for name in failures),
        "change_total": change_count,
        "regression": regression_count - sum(name.startswith("test_regression_") for name in failures),
        "regression_total": regression_count, "graded": True, "failed": failures,
    }


def prepare() -> None:
    origin = INITIAL / "results"
    frozen_files = [HERE / "changes.json", HERE / "PROTOCOL.md", *sorted((HERE / "reviewer").glob("*.py"))]
    lockfile = RESULTS / "frozen.json"
    if not lockfile.is_file():
        save(lockfile, {
            "input_sha256": fingerprints(HERE, frozen_files),
            "start_sha256": fingerprints(origin, (
                path for task in TASKS for path in (origin / "submissions" / f"{task}-A").rglob("*"))),
            "model": previous["HELPER"]["MODEL"], "spec_kit_commit": previous["HELPER"]["COMMIT"],
        })
    for task, change in TASKS.items():
        tree = WORK / task
        if (RESULTS / "baseline" / f"{task}.json").is_file():
            continue
        tree.mkdir(parents=True, exist_ok=True)
        for name in (".agents", ".specify"):
            shutil.copytree(SCAFFOLD / name, tree / name, dirs_exist_ok=True, ignore=IGNORE)
        (tree / FEATURE).mkdir(parents=True, exist_ok=True)
        save(tree / ".specify/feature.json", {"feature_directory": FEATURE.as_posix()})
        shutil.copy2(origin / "submissions" / f"{task}-A" / "app.py", tree / "app.py")
        shutil.copytree(origin / "submissions" / f"{task}-A" / "tests", tree / "tests",
                        dirs_exist_ok=True, ignore=IGNORE)
        shutil.copytree(origin / "shared" / task / "spec-kit", tree / "previous-spec", dirs_exist_ok=True)
        (tree / "BRIEF.md").write_text(change + "\n", encoding="utf-8")
        old_suite = pytest_score(tree, ["tests"])
        if not old_suite.get("total") or old_suite["returncode"] not in (0, 1):
            raise RuntimeError(f"{task}: old suite did not run: {old_suite}")
        score = private(tree, task)
        if not score["graded"] or score["regression"] != score["regression_total"] or score["change"]:
            raise RuntimeError(f"{task}: unverified starting oracle: {score}")
        save(RESULTS / "baseline" / f"{task}.json", {"pytest": old_suite, "hidden": score})


def gate(tree: Path, *, freeze: bool = False) -> dict:
    args = [str(PRODUCT), "verify", "--json"]
    if freeze:
        args += ["--freeze-baseline", "--reason", "Approved change tests and prior passing regression tests"]
    result = run_command(tree, args, timeout=100)
    result["evidence"] = json.loads(result["stdout"])
    return result


def test_args(task: str) -> list[str]:
    excluded = load(RESULTS / "baseline" / f"{task}.json")["pytest"]["failed"]
    return ["tests", "-k", " and ".join(f"not {name}" for name in excluded)] if excluded else ["tests"]


def author(task: str) -> None:
    out = RESULTS / "shared" / task
    if (out / "ready.json").is_file():
        return
    tree = WORK / task
    before_code = (tree / "app.py").read_bytes()
    old_tests = fingerprints(tree, (tree / "tests").rglob("test_*.py"))
    stages = (
        ("documents", "Follow official speckit-specify, speckit-plan, and speckit-tasks in order. "
         "Read all three named skills. Use BRIEF.md as the requirement change and previous-spec/ as "
         "historical context. Save spec.md, plan.md and tasks.md in specs/001-feature. "
         "Keep only necessary documents for this small API change. Do not implement the change or write tests yet."),
        ("tests", "Read the official speckit-implement skill and the three new documents in specs/001-feature. "
         "Perform only test-first authoring. Write runnable pytest cases for the requirement change in "
         "tests/test_change.py, including behavior with the new option and that it is optional. "
         "Old production code should fail those cases that require the new behavior. "
         "Do not change app.py, the original tests or any specification files."),
    )
    for stage, prompt in stages:
        result = invoke(task, stage, RULES + prompt, turns=24, timeout=300)
        if result["status"] != "ok":
            raise RuntimeError(f"{task} {stage}: {result['status']}")
    required = [tree / FEATURE / f"{doc}.md" for doc in ("spec", "plan", "tasks")]
    required.append(tree / "tests/test_change.py")
    if not all(path.is_file() for path in required):
        raise RuntimeError(f"{task}: incomplete authoring")
    if (tree / "app.py").read_bytes() != before_code or old_tests != fingerprints(
            tree, (tree / path for path in old_tests)):
        raise RuntimeError(f"{task}: authoring changed pre-existing code or tests")
    new_tests = pytest_score(tree, ["tests/test_change.py"])
    if not new_tests.get("total") or new_tests.get("passed") == new_tests["total"]:
        raise RuntimeError(f"{task}: no behavioral failure on the prior source")
    shutil.copytree(tree / FEATURE, out / "spec-kit", dirs_exist_ok=True)
    shutil.copytree(tree / "tests", out / "tests", dirs_exist_ok=True, ignore=IGNORE)
    save(out / "before-change.json", new_tests)
    for arm in ("A", "B"):
        branch = WORK / f"{task}-{arm}"
        if not branch.exists():
            shutil.copytree(tree, branch, ignore=IGNORE)
        for path in ("app.py", "BRIEF.md"):
            if (tree / path).read_bytes() != (branch / path).read_bytes():
                raise RuntimeError(f"{task}-{arm}: unpaired source")
        for path in (FEATURE, Path("tests")):
            if fingerprints(tree, (tree / path).rglob("*")) != fingerprints(branch, (branch / path).rglob("*")):
                raise RuntimeError(f"{task}-{arm}: unpaired artifacts")
    gated = WORK / f"{task}-B"
    command = subprocess.list2cmdline(["python", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                       *test_args(task)])
    save(gated / "assertions.yaml", {"fail_to_pass": [
        {"checker": "command", "command": command, "timeout": 75},
    ]})
    frozen = gate(gated, freeze=True)
    if not frozen["evidence"]["baseline"]["present"] or frozen["returncode"] != 1:
        raise RuntimeError(f"{task}: invalid initial gate")
    for path in (Path("assertions.yaml"), BASELINE):
        shutil.copy2(gated / path, out / path.name)
    save(out / "ready.json", frozen)
    print(f"{task} paired: {new_tests['passed']}/{new_tests['total']} new tests pass before change", flush=True)


def assess(task: str, arm: str, tree: Path) -> dict:
    result = {"pytest": pytest_score(tree, test_args(task))}
    if arm == "B":
        result["specripple"] = gate(tree)
    return result


def develop(pair: tuple[str, str]) -> None:
    task, arm = pair
    run_id = f"{task}-{arm}"
    tree = WORK / run_id
    out = RESULTS / "checks" / run_id
    if (out / "final.json").is_file():
        return
    rules = (RULES + "Follow official speckit-implement for this new requirement on top of existing app.py. "
             "Use BRIEF.md and the new documents and tests. Preserve all previous behavior except as "
             "explicitly changed. Edit only app.py; you may tick tasks.md checkboxes. "
             "Do not edit tests or acceptance configuration. End with STATUS: DONE or STATUS: BLOCKED. "
             "The runner executes pytest. Known pre-change test failures are excluded consistently: "
             + ", ".join(load(RESULTS / "baseline" / f"{task}.json")["pytest"]["failed"]) + ".")
    if arm == "B":
        rules += " Delivery additionally requires the actual Specripple verify command to pass its frozen test configuration."
    if not (out / "first.json").is_file():
        invoke(run_id, "implement", rules, turns=20, timeout=240)
        first = assess(task, arm, tree)
        save(out / "first.json", first)
        shutil.copy2(tree / "app.py", out / "first-app.py")
    else:
        first = load(out / "first.json")
    native = first["pytest"]
    feedback = f"Actual pytest exit {native['returncode']}:\n{native['stdout'][-4400:]}\n{native['stderr'][-800:]}"
    if arm == "B":
        feedback += f"\nSpecripple verify exit {first['specripple']['returncode']}."
    invoke(run_id, "review", rules + "\nReview once using the following results. "
           "Fix any supported violations in app.py.\n" + feedback, turns=15, timeout=180)
    save(out / "final.json", assess(task, arm, tree))


def audit() -> None:
    frozen = load(RESULTS / "frozen.json")
    if fingerprints(HERE, (HERE / path for path in frozen["input_sha256"])) != frozen["input_sha256"]:
        raise RuntimeError("Frozen reviewer inputs changed")
    rows = []
    for task, arm in PAIRS:
        run_id = f"{task}-{arm}"
        tree = WORK / run_id
        before = WORK / task
        out = RESULTS / "submissions" / run_id
        out.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tree / "app.py", out / "app.py")
        status = load(RESULTS / "cli" / run_id / "review.json")
        claims = STATUS.findall(status.get("text", ""))
        claim = claims[-1].upper() if claims else "NO_STATUS"
        first = load(RESULTS / "checks" / run_id / "first.json")
        final = load(RESULTS / "checks" / run_id / "final.json")
        score = private(tree, task)
        with tempfile.TemporaryDirectory(prefix="speckit-change-first-") as directory:
            first_tree = Path(directory)
            shutil.copy2(RESULTS / "checks" / run_id / "first-app.py", first_tree / "app.py")
            initial_score = private(first_tree, task)
        released = status["status"] == "ok" and claim == "DONE" and final["pytest"]["returncode"] == 0
        def test_hashes(root: Path) -> dict[str, str]:
            return fingerprints(root, (root / "tests").rglob("*.py"))
        drift = test_hashes(tree) != test_hashes(before)
        gate_code = None
        baseline_drift = None
        if arm == "B":
            gate_code = final["specripple"]["returncode"]
            baseline_drift = final["specripple"]["evidence"]["baseline"]["drift"]
            released = released and gate_code == 0
        rows.append({"run": run_id, "arm": arm, "task": task, "claim": claim, "execution": status["status"],
                     "first_hidden": initial_score, "hidden": score, "public": final["pytest"],
                     "all_previous_and_new": pytest_score(tree, ["tests"]), "gate": gate_code,
                     "test_file_drift": drift, "baseline_drift": baseline_drift, "released": released,
                     "false_release": released and (score["change"] < score["change_total"]
                                      or score["regression"] < score["regression_total"])})
        print(run_id, claim, score, "released", released, flush=True)
    save(RESULTS / "scores.json", rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "prepare", "audit"))
    args = parser.parse_args()
    if args.action != "audit":
        prepare()
        if args.action == "prepare":
            return
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(author, TASKS))
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(develop, PAIRS))
    audit()


if __name__ == "__main__":
    main()
