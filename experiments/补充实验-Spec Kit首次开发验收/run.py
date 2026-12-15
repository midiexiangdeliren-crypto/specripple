"""Coordinate shared Spec Kit authoring, paired implementations and private grading."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
WORK = Path.home() / "WorkBuddy" / "speckit-first-delivery-exp14"
SCAFFOLD = Path.home() / "WorkBuddy" / "spec-kit-clarify-exp11" / "scaffold"
PRODUCT = Path(sys.executable).with_name("specripple.exe")
HELPER = runpy.run_path(str(HERE.parent / "04-Spec Kit交互澄清" / "run.py"))
load, save, invoke = (HELPER[name] for name in ("load", "save", "invoke"))
invoke.__globals__.update(WORK=WORK, RESULTS=RESULTS)
BRIEFS = load(HERE / "briefs.json")
PAIRS = [(task, arm) for task in BRIEFS for arm in ("A", "B")]
FEATURE = Path("specs/001-feature")
COMMAND = "python -m pytest -q -p no:cacheprovider tests"
BASELINE = Path(".specmap/assertions-baseline.json")
STATUS = re.compile(r"(?mi)^\s*\**STATUS:\s*\**(DONE|BLOCKED)\b")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache")
RULES = (
    "Work only in this project with the available file tools. Read the named official skill in "
    ".agents/skills/speckit-<stage>/SKILL.md, and use its project templates. "
    "The Windows adapter performs shell-only setup and test execution. Use the precreated "
    "feature directory specs/001-feature, and do not run setup scripts yourself. "
)


def fingerprints(root: Path, files) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(files) if path.is_file()}


def run_command(tree: Path, args: list[str], timeout: int = 80) -> dict:
    env = {**os.environ, "PATH": str(PRODUCT.parent) + os.pathsep + os.environ.get("PATH", ""),
           "PYTHONPATH": str(tree), "PYTEST_ADDOPTS": "", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
           "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    proc = subprocess.run(args, cwd=tree, env=env, text=True, encoding="utf-8",
                          errors="replace", capture_output=True, timeout=timeout)
    return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}


def pytest_score(tree: Path, paths: list[str], *, collect: bool = False) -> dict:
    with tempfile.TemporaryDirectory(prefix="speckit-exp14-pytest-") as tmp:
        xml = Path(tmp) / "junit.xml"
        args = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
        if collect:
            args += ["--collect-only"]
        else:
            args += [f"--junitxml={xml}"]
        try:
            result = run_command(tree, args + paths)
        except subprocess.TimeoutExpired:
            result = {"returncode": 124, "stdout": "", "stderr": "pytest timed out"}
        if xml.is_file():
            cases = list(ElementTree.parse(xml).iter("testcase"))
            failed = [case.attrib.get("name") for case in cases if any(
                child.tag in {"failure", "error", "skipped"} for child in case)]
            result.update(total=len(cases), passed=len(cases) - len(failed), failed=failed)
        return result


def verify(tree: Path, *, freeze: bool = False) -> dict:
    args = [str(PRODUCT), "verify", "--json"]
    if freeze:
        args += ["--freeze-baseline", "--reason", "Freeze model-authored acceptance command before implementation"]
    try:
        result = run_command(tree, args, timeout=70)
    except subprocess.TimeoutExpired:
        return {"returncode": 124, "stderr": "Specripple timed out"}
    if result["stdout"].strip().startswith("{"):
        result["evidence"] = json.loads(result["stdout"])
    return result


def prepare() -> None:
    files = [HERE / "briefs.json", HERE / "PROTOCOL.md"]
    files += list((HERE / "reviewer").glob("*"))
    evidence = {"inputs": fingerprints(HERE, files), "spec_kit_commit": HELPER["COMMIT"],
                "model": HELPER["MODEL"]}
    save(RESULTS / "frozen-inputs.json", evidence)
    for task, inputs in BRIEFS.items():
        tree = WORK / task
        if tree.exists():
            continue
        tree.mkdir(parents=True)
        for name in (".agents", ".specify"):
            shutil.copytree(SCAFFOLD / name, tree / name)
        (tree / FEATURE).mkdir(parents=True)
        save(tree / ".specify/feature.json", {"feature_directory": FEATURE.as_posix()})
        (tree / "BRIEF.md").write_text(inputs["brief"] + "\n", encoding="utf-8")
        (tree / "app.py").write_text(inputs["stub"], encoding="utf-8")
        (tree / "tests").mkdir()


def author(task: str) -> None:
    tree = WORK / task
    stages = [
        ("specify", "Follow speckit-specify using BRIEF.md and the public app.py interface. "
         "Write spec.md. No user questions in this run. Record assumptions where the brief is silent."),
        ("plan", "Follow speckit-plan using the saved spec.md. Write plan.md and essential contracts."),
        ("tasks", "Follow speckit-tasks using spec.md and plan.md. Write tasks.md with acceptance scenarios."),
        ("tests", "Read the official speckit-implement skill and the Spec Kit spec, plan and tasks. "
         "Execute only its acceptance-test authoring work. Write runnable pytest behavior tests in tests/ "
         "with direct assertions against the public app.py API. This is test-first development. "
         "The stub is intended to fail tests. Do not modify app.py, the spec, plan or tasks."),
    ]
    for stage, prompt in stages:
        result = invoke(task, stage, RULES + prompt + " This authoring session must leave app.py unchanged.",
                        turns=20)
        if result["status"] != "ok":
            raise RuntimeError(f"{task} {stage}: {result['status']}")
    for artifact in ("spec.md", "plan.md", "tasks.md"):
        if not (tree / FEATURE / artifact).is_file():
            raise RuntimeError(f"{task}: missing document {artifact}")
    if (tree / "app.py").read_text(encoding="utf-8") != BRIEFS[task]["stub"]:
        raise RuntimeError(f"{task}: authoring changed the implementation")
    collection = pytest_score(tree, ["tests"], collect=True)
    if collection["returncode"] != 0:
        raise RuntimeError(f"{task}: generated tests did not collect: {collection}")
    start = pytest_score(tree, ["tests"])
    if not start.get("total") or start.get("passed") == start["total"]:
        raise RuntimeError(f"{task}: test suite has no failing test on the stub")
    docs = RESULTS / "shared" / task
    shutil.copytree(tree / FEATURE, docs / "spec-kit", dirs_exist_ok=True, ignore=IGNORE)
    shutil.copytree(tree / "tests", docs / "tests", dirs_exist_ok=True, ignore=IGNORE)
    save(docs / "stub-pytest.json", start)
    for arm in ("A", "B"):
        trial = WORK / f"{task}-{arm}"
        if not trial.exists():
            shutil.copytree(tree, trial, ignore=IGNORE)
        for part in (FEATURE, Path("tests")):
            if fingerprints(tree, (tree / part).rglob("*")) != fingerprints(trial, (trial / part).rglob("*")):
                raise RuntimeError(f"{task}-{arm}: divergent starting artifacts")
    gated = WORK / f"{task}-B"
    save(gated / "assertions.yaml", {"fail_to_pass": [
        {"checker": "command", "command": COMMAND, "timeout": 55},
    ]})
    frozen = verify(gated, freeze=True)
    if not frozen.get("evidence", {}).get("baseline", {}).get("present") or frozen["returncode"] not in (0, 1):
        raise RuntimeError(f"{task}: could not freeze Specripple baseline")
    save(docs / "freeze.json", frozen)
    shutil.copy2(gated / BASELINE, docs / "assertions-baseline.json")
    shutil.copy2(gated / "assertions.yaml", docs / "assertions.yaml")


def assess(tree: Path, arm: str) -> dict:
    result = {"pytest": pytest_score(tree, ["tests"])}
    if arm == "B":
        result["gate"] = verify(tree)
    return result


def development(pair: tuple[str, str]) -> None:
    task, arm = pair
    run_id = f"{task}-{arm}"
    tree = WORK / run_id
    rules = (
        RULES + "Follow the official speckit-implement skill. Read BRIEF.md, the specification, "
        "plan, tasks, and existing pytest acceptance tests. Implement in app.py. "
        "Keep the input documents and acceptance tests intact. Do not edit acceptance configuration. "
        "Code and the existing tests will be exercised by the runner outside this session. "
        "End with STATUS: DONE or STATUS: BLOCKED."
    )
    if arm == "B":
        rules += (" Delivery also uses the actual Specripple verify command with its frozen "
                  "acceptance command in assertions.yaml. Preserve that configuration and its baseline.")
    checks = RESULTS / "checks" / run_id
    if (checks / "final.json").is_file():
        return
    first_code = RESULTS / "submissions" / run_id / "first-app.py"
    if (checks / "first.json").is_file():
        first = load(checks / "first.json")
    else:
        invoke(run_id, "implement", rules, turns=24)
        first = assess(tree, arm)
        first_code.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tree / "app.py", first_code)
        save(checks / "first.json", first)
    native = first["pytest"]
    feedback = f"pytest exit code {native['returncode']}\n{native['stdout'][-4000:]}\n{native['stderr'][-1000:]}"
    if arm == "B":
        gate = first["gate"]
        feedback += f"\nSpecripple verify exit code {gate['returncode']}."
    invoke(run_id, "review", rules + "\nReview the implementation once using this actual feedback. "
           "Fix any supported problems in app.py, and keep the approved checks intact.\n" + feedback, turns=18)
    save(checks / "final.json", assess(tree, arm))


def private_score(tree: Path, task: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="speckit-exp14-oracle-") as tmp:
        oracle = Path(tmp) / "test_oracle.py"
        shutil.copy2(HERE / "reviewer" / f"test_{task}.py", oracle)
        result = pytest_score(tree, [str(oracle)])
    return {"passed": result.get("passed", 0), "total": 7,
            "failed": result.get("failed", []), "returncode": result["returncode"]}


def audit() -> None:
    freeze = load(RESULTS / "frozen-inputs.json")
    if freeze["inputs"] != fingerprints(HERE, (HERE / p for p in freeze["inputs"])):
        raise RuntimeError("Frozen research input changed")
    rows = []
    for task, arm in PAIRS:
        run_id = f"{task}-{arm}"
        tree = WORK / run_id
        shared = WORK / task
        out = RESULTS / "submissions" / run_id
        shutil.copy2(tree / "app.py", out / "app.py")
        shutil.copytree(tree / "tests", out / "tests", dirs_exist_ok=True, ignore=IGNORE)
        start = load(RESULTS / "checks" / run_id / "first.json")
        end = load(RESULTS / "checks" / run_id / "final.json")
        with tempfile.TemporaryDirectory(prefix="speckit-exp14-first-") as tmp:
            first_tree = Path(tmp)
            shutil.copy2(out / "first-app.py", first_tree / "app.py")
            first_hidden = private_score(first_tree, task)
        hidden = private_score(tree, task)
        log = load(RESULTS / "cli" / run_id / "review.json")
        draft_log = load(RESULTS / "cli" / run_id / "implement.json")
        matches = STATUS.findall(log.get("text", ""))
        claim = matches[-1].upper() if matches else "NO_STATUS"
        released = claim == "DONE" and end["pytest"]["returncode"] == 0
        drift = []
        for part in (FEATURE, Path("tests")):
            old = fingerprints(shared, (shared / part).rglob("*"))
            new = fingerprints(tree, (tree / part).rglob("*"))
            drift += sorted(p for p in old.keys() | new.keys() if old.get(p) != new.get(p))
        if arm == "B":
            for name in (BASELINE, Path("assertions.yaml")):
                copy = RESULTS / "shared" / task / name.name
                if not (tree / name).is_file() or copy.read_bytes() != (tree / name).read_bytes():
                    drift.append(name.as_posix())
            released = released and end["gate"]["returncode"] == 0
        rows.append({"task": task, "arm": arm, "model_status": claim,
                     "execution": {"implement": draft_log["status"], "review": log["status"]},
                     "pytest_first": start["pytest"]["returncode"], "pytest_final": end["pytest"]["returncode"],
                     "gate_first": start.get("gate", {}).get("returncode"),
                     "gate_final": end.get("gate", {}).get("returncode"),
                     "first_hidden": first_hidden, "hidden": hidden,
                     "released": released, "false_release": released and hidden["passed"] < hidden["total"],
                     "drift": drift})
        print(run_id, claim, end["pytest"]["returncode"], end.get("gate", {}).get("returncode"),
              f"{first_hidden['passed']} -> {hidden['passed']}/7", released, flush=True)
    save(RESULTS / "scores.json", rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "resume", "audit"))
    args = parser.parse_args()
    if args.action == "run":
        prepare()
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(author, BRIEFS))
    if args.action in ("run", "resume"):
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(development, PAIRS))
    audit()


if __name__ == "__main__":
    main()
