"""Run both WorkBuddy arms and replay their tests against frozen implementations."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

from cases import CASES

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
WORK = Path.home() / "WorkBuddy" / "specripple-coverage-gap-pilot"
SPEC = Path("specs/001-feature")
PRODUCT = HERE.parents[1]
PLUGIN = PRODUCT / ".venv/Scripts/specripple.exe"
HELPER = runpy.run_path(str(HERE.parent / "04-Spec Kit交互澄清" / "run.py"))
PREVIOUS = runpy.run_path(str(HERE.parent / "补充实验-Spec Kit首次开发验收" / "run.py"))
save, invoke = HELPER["save"], HELPER["invoke"]
run_command, fingerprints = PREVIOUS["run_command"], PREVIOUS["fingerprints"]
invoke.__globals__.update(WORK=WORK, RESULTS=RESULTS)
SCAFFOLD = PREVIOUS["SCAFFOLD"]
COMMON = (
    "Use only files in this project. Read the official .agents/skills/"
    "speckit-implement/SKILL.md and the current spec, plan and tasks in "
    "specs/001-feature. The adapter handles shell work and independently runs pytest. "
    "Do not use other skills or workflows except the additional evidence explicitly provided here. "
)
TREATMENT = (
    "Use IMPACT.json, the actual Specripple impact --record output from the current "
    "change. Review its affected artifacts and source paths against the current "
    "acceptance scenarios. For affected tests decide whether existing checks are "
    "sufficient or need changing. Use Specripple's fail-to-pass principle for "
    "changed behavior and preserve applicable baseline regression coverage. "
)


def prepare(name, arm, case):
    tree = WORK / f"{name}-{arm}"
    if tree.exists():
        raise RuntimeError(f"Use a fresh run directory: {tree}")
    (tree / SPEC).mkdir(parents=True)
    for directory in (".agents", ".specify"):
        shutil.copytree(SCAFFOLD / directory, tree / directory)
    save(tree / ".specify/feature.json", {"feature_directory": SPEC.as_posix()})
    (tree / "app.py").write_text(case["implementation"].format(**case["old"]), encoding="utf-8")
    (tree / "tests").mkdir()
    (tree / "tests/test_public.py").write_text(case["public"], encoding="utf-8")
    rules = "".join(
        f"### {code}\n\n**Acceptance Scenarios**:\n\n1. {text}\n\n"
        for code, text in case["rules"].items()
    )
    (tree / SPEC / "spec.md").write_text(f"# {case['title']}\n\n{rules}", encoding="utf-8")
    (tree / SPEC / "plan.md").write_text(
        "# Plan\n\nRetain the public API in app.py. Use pytest in tests/ for acceptance.\n", encoding="utf-8"
    )
    (tree / SPEC / "tasks.md").write_text(
        "# Tasks\n\n- [ ] Review acceptance coverage against the current specification.\n"
        "- [ ] Address any uncovered behavior.\n", encoding="utf-8"
    )
    if arm == "B":
        graph = tree / "artifacts/spec"
        graph.mkdir(parents=True)
        entry = (
            "---\nid: REQ-001\ntype: req\nstatus: active\n"
            f"title: {case['title']}\nsources:\n  - app.py\n  - tests/test_public.py\n"
            f"  - {SPEC.as_posix()}/spec.md\n---\n\n## Acceptance\n\n{rules}"
        )
        (graph / "REQ-001.md").write_text(entry, encoding="utf-8")
        index = run_command(tree, [str(PLUGIN), "index"])
        impact = run_command(tree, [str(PLUGIN), "impact", "REQ-001", "--record", "--json"])
        save(RESULTS / "impact" / f"{name}.json", {"index": index, "impact": impact})
        if index["returncode"] != 0 or impact["returncode"] != 0:
            raise RuntimeError(f"{name}: Specripple impact setup failed: {index} {impact}")
        save(tree / "IMPACT.json", json.loads(impact["stdout"]))
    return tree


def replay(source, public, files):
    with tempfile.TemporaryDirectory(prefix="specripple-behavior-replay-") as directory:
        tree = Path(directory)
        (tree / "app.py").write_text(source, encoding="utf-8")
        (tree / "tests").mkdir()
        (tree / "tests/test_public.py").write_text(public, encoding="utf-8")
        for path in files:
            shutil.copyfile(path, tree / "tests" / path.name)
        xml = tree / "junit.xml"
        result = run_command(tree, [
            sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            f"--junitxml={xml}", "tests",
        ])
        cases = list(ElementTree.parse(xml).iter("testcase")) if xml.is_file() else []
        result["cases"] = {}
        for case in cases:
            entry = {"status": "passed"}
            for tag in ("failure", "error", "skipped"):
                child = case.find(tag)
                if child is not None:
                    entry = {"status": tag, "details": child.text or ""}
                    break
            identifier = f"{case.get('classname')}::{case.get('name')}"
            result["cases"][identifier] = entry
        return result


def versions(case):
    configs = {"old": case["old"], "correct": case["new"]}
    for rule, field in case["revert"].items():
        configs[rule] = {**case["new"], field: case["old"][field]}
    return {
        name: case["implementation"].format(**config)
        for name, config in configs.items()
    }


def is_assertion(entry):
    return entry["status"] == "failure" and "AssertionError" in entry["details"]


def validate_fixture(name, case):
    with tempfile.TemporaryDirectory(prefix="specripple-fixture-") as directory:
        oracle = Path(directory) / "test_oracle.py"
        oracle.write_text(case["oracle"], encoding="utf-8")
        evidence = {key: replay(source, case["public"], [oracle]) for key, source in versions(case).items()}
    expected = {"old": {"US1", "US2"}, "correct": set(), "US1": {"US1"}, "US2": {"US2"}}
    for key, run in evidence.items():
        failed = {test.split("::test_")[-1] for test, item in run["cases"].items() if is_assertion(item)}
        assert len(run["cases"]) == (4 if name == "shipping" else 3), run
        assert all(item["status"] == "passed" or is_assertion(item) for item in run["cases"].values()), run
        assert failed == expected[key] and run["returncode"] == bool(failed), run
    save(RESULTS / "fixture" / f"{name}.json", evidence)


def audit_result(output):
    text = output["text"].strip()
    fence = chr(96) * 3
    fenced = re.match(rf"^{fence}(?:json)?\s*(.*?)\s*{fence}", text, re.DOTALL)
    if fenced:
        text = fenced[1]
    try:
        content = json.loads(text)
        if set(content) == {"US1", "US2", "US3"} and all(
            item["status"] in {"covered", "gap"} and isinstance(item["evidence"], str)
            for item in content.values()
        ):
            return content
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def trial(name, arm, case, tree):
    label = f"{name}-{arm}"
    directions = COMMON + (TREATMENT if arm == "B" else "")
    initial = fingerprints(tree, tree.rglob("*"))
    audit = invoke(label, "audit", directions +
                   "Compare the existing tests with US1, US2 and US3. Do not edit files. "
                   "Return only a JSON object keyed by the three IDs. Each value must have "
                   "status (exactly covered or gap) and evidence (a string with reasoning).",
                   turns=16, timeout=180)
    after_audit = fingerprints(tree, tree.rglob("*"))
    findings = audit_result(audit) if audit["status"] == "ok" else None
    result = {"audit_status": audit["status"], "audit": findings,
              "audit_scope_ok": initial == after_audit}
    if findings is None or not result["audit_scope_ok"]:
        return result
    save(tree / "AUDIT.json", findings)
    before = fingerprints(tree, tree.rglob("*"))
    tests = invoke(label, "tests", directions +
                   "Read AUDIT.json, the frozen output of your arm's audit. Add pytest tests "
                   "for scenarios your audit marked gap, using a new tests/test_change.py. "
                   "Other files must remain unchanged. Refer to the public API and the spec. "
                   "Finish after writing the test file and report which scenarios are covered.",
                   turns=16, timeout=180)
    after = fingerprints(tree, tree.rglob("*"))
    added = sorted(after.keys() - before.keys())
    allowed = [path for path in added if re.fullmatch(r"tests/test_[\w]+\.py", path)]
    scope_ok = all(after.get(path) == digest for path, digest in before.items()) and added == allowed
    submission = RESULTS / "submissions" / label
    submission.mkdir(parents=True, exist_ok=True)
    for path in ["AUDIT.json", *allowed]:
        shutil.copyfile(tree / path, submission / Path(path).name)
    replays = {
        stage: replay(source, case["public"], [submission / Path(path).name for path in allowed])
        for stage, source in versions(case).items()
    }
    save(RESULTS / "replay" / f"{label}.json", replays)
    correct = replays["correct"]
    valid = scope_ok and correct["returncode"] == 0 and all(
        item["status"] == "passed" for item in correct["cases"].values()
    )
    caught = {
        rule: [
            node for node, item in replays[rule]["cases"].items()
            if node in correct["cases"] and not node.split("::")[0].endswith("test_public") and is_assertion(item)
        ] if valid and replays[rule]["returncode"] == 1 else []
        for rule in case["revert"]
    }
    result.update(tests_status=tests["status"], tests_scope_ok=scope_ok, submitted=allowed,
                  clean_correct_run=valid, discriminating_assertions=caught)
    return result


def main():
    if (RESULTS / "frozen.json").exists():
        raise SystemExit("Existing run preserved. Set a fresh run location for another trial.")
    save(RESULTS / "frozen.json", {
        "protocol": fingerprints(HERE, [HERE / file for file in ("PROTOCOL.md", "cases.py", "run.py")]),
        "spec_kit_commit": HELPER["COMMIT"], "model": HELPER["MODEL"],
        "plugin_version": run_command(HERE, [str(PLUGIN), "--version"]),
        "workbuddy_version": run_command(HERE, [str(HELPER["CLI"]), "--version"]),
        "plugin_source": fingerprints(PRODUCT, (PRODUCT / "src/specripple").glob("*.py")),
    })
    for name, case in CASES.items():
        validate_fixture(name, case)
    pairs = {
        (name, arm): prepare(name, arm, case)
        for name, case in CASES.items() for arm in ("A", "B")
    }
    for name in CASES:
        inventories = [
            fingerprints(pairs[name, arm], (
                pairs[name, arm] / path for path in ("app.py", "tests/test_public.py",
                    SPEC / "spec.md", SPEC / "plan.md", SPEC / "tasks.md")
            )) for arm in ("A", "B")
        ]
        assert inventories[0] == inventories[1]
        save(RESULTS / "fixture" / f"{name}-shared.json", inventories[0])
    scores = {}
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            (name, arm): executor.submit(trial, name, arm, CASES[name], tree)
            for (name, arm), tree in pairs.items()
        }
        for (name, arm), future in futures.items():
            scores[f"{name}-{arm}"] = future.result()
            save(RESULTS / "scores.json", scores)


if __name__ == "__main__":
    main()

