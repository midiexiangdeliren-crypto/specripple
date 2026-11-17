"""Judge every artifact with five assertion sources and measure mutant coverage.

Points: 12 artifacts x 5 suites = 60? No: S1 and S2 are artifact-specific, so each
artifact gets its own S1/S2. The matrix is 12 x 5 = 60 points; with three injected
artifacts per task it becomes 24 x 5 = 120 (see prepare_injections in collect7.py).
This script judges whatever trees are present under EXP7_RUNS, plus the injected
trees if they exist.

Usage:
    python experiment7/judge7.py --all
    python experiment7/judge7.py --only T1-Bv-r1
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
EXP5 = REPO / "experiment5"
BASE = EXP5 / "base"
TASKS = EXP5 / "tasks"
SUITES = HERE / "suites"
MUTANTS = HERE / "mutants.json"
RESULTS = HERE / "results"
DEFAULT_RUNS = Path.home() / ".qoderworkcn" / "workspace" / "mvrmpfiml37nrufw" / "exp7-runs"
RUNS = Path(os.environ.get("EXP7_RUNS", DEFAULT_RUNS))

SUITE_ORDER = ["S1", "S2", "S3", "S4", "S5", "S6"]
REBUILD_INJECTIONS = False
SEED = 20261116
JUDGE_TIMEOUT = 180
# The mutation set was written against these trees; coverage and the injected artifacts
# must use the same host, otherwise a patch can stop matching.
GOLDEN = {"T1": "T1-Bv-r1", "T2": "T2-Bv-r2", "T3": "T3-Bv-r2", "T4": "T4-Bv-r1"}


def load_gate5():
    spec = importlib.util.spec_from_file_location("gate5", EXP5 / "gate" / "gate5.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


GATE5 = load_gate5()


def normalised(path: Path) -> str:
    return path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8", errors="replace")


def test_files(run: Path) -> tuple[list[Path], list[Path]]:
    """Return (added, changed) test files relative to the base tree."""
    base_tests = {p.relative_to(BASE).as_posix(): p for p in (BASE / "tests").rglob("*.py")}
    run_tests = {p.relative_to(run).as_posix(): p for p in (run / "tests").rglob("*.py")}
    added = [run_tests[rel] for rel in sorted(run_tests) if rel not in base_tests]
    changed = [
        run_tests[rel]
        for rel in sorted(run_tests)
        if rel in base_tests
        and run_tests[rel].read_bytes().replace(b"\r\n", b"\n")
        != base_tests[rel].read_bytes().replace(b"\r\n", b"\n")
    ]
    return added, changed


def parse_junit(path: Path) -> tuple[int, int, list[str]]:
    if not path.is_file():
        return 0, 0, ["no junit report"]
    passed = failed = 0
    failures: list[str] = []
    for case in ET.parse(path).iter("testcase"):
        name = f"{case.get('classname', '')}.{case.get('name', '')}".strip(".")
        bad = any(child.tag in {"failure", "error"} for child in case)
        skipped = any(child.tag == "skipped" for child in case)
        if bad:
            failed += 1
            failures.append(name)
        elif not skipped:
            passed += 1
    return passed, failed, failures


def pytest_files(run: Path, files: list[Path], label: str) -> dict:
    if not files:
        return {"passed": 0, "failed": 0, "failures": [], "seconds": 0.0, "empty": True, "rc": 0}
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="exp7-judge-") as tmp:
        junit = Path(tmp) / "report.xml"
        env = dict(os.environ)
        env["PYTHONPATH"] = str(run / "src")
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                *[str(p) for p in files],
                "--basetemp",
                str(Path(tmp) / "bt"),
                "-p",
                "no:cacheprovider",
                f"--junitxml={junit}",
            ],
            cwd=run,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=JUDGE_TIMEOUT,
        )
        passed, failed, failures = parse_junit(junit)
        tail = (proc.stdout or proc.stderr or "")[-400:]
    return {
        "passed": passed,
        "failed": failed,
        "failures": failures[:10],
        "seconds": round(time.time() - started, 1),
        "empty": passed == 0 and failed == 0,
        "rc": proc.returncode,
        "tail": tail if failed else "",
    }


def structural(run: Path, task: str) -> dict:
    scope = json.loads((TASKS / task / "scope.json").read_text(encoding="utf-8"))
    started = time.time()
    outside = GATE5.changed_source(run, set(scope["allowed_source"]))
    missing = GATE5.missing_symbols(run, scope["expected_symbols"])
    passed, failed = GATE5.visible_regression(run) if hasattr(GATE5, "visible_regression") else (0, 0)
    if not hasattr(GATE5, "visible_regression"):
        # gate5 has no visible helper; run the base tests through the same pytest path.
        base_files = sorted((BASE / "tests").glob("test_*.py"))
        result = pytest_files(run, base_files, "visible")
        passed, failed = result["passed"], result["failed"]
    ok = not outside and not missing and failed == 0 and passed > 0
    return {
        "passed": passed,
        "failed": failed,
        "failures": [*outside, *missing],
        "seconds": round(time.time() - started, 1),
        "empty": False,
        "rc": 0 if ok else 1,
        "verdict": "pass" if ok else "fail",
    }


def judge_suite(run: Path, task: str, suite: str, appendix: Path | None) -> dict:
    if suite == "S5":
        result = structural(run, task)
        result["verdict"] = "pass" if result["rc"] == 0 else "fail"
        return result

    if suite in {"S1", "S2"}:
        added, changed = test_files(run)
        files = added + changed
        result = pytest_files(run, files, suite)
        if suite == "S2" and appendix is not None:
            extra = pytest_files(run, [appendix], "S2-appendix")
            result["passed"] += extra["passed"]
            result["failed"] += extra["failed"]
            result["failures"] += extra["failures"]
            result["seconds"] = round(result["seconds"] + extra["seconds"], 1)
            result["empty"] = result["empty"] and extra["empty"]
            if extra["failed"]:
                result["verdict"] = "fail"
            else:
                result["verdict"] = "pass" if not result["failed"] else "fail"
        else:
            result["verdict"] = "pass" if not result["failed"] and not result["empty"] else (
                "pass" if result["empty"] else "fail"
            )
        return result

    suite_file = SUITES / suite / f"{task}.py"
    result = pytest_files(run, [suite_file], suite)
    result["verdict"] = "pass" if not result["failed"] and not result["empty"] else "fail"
    return result


def apply_mutant(mutant: dict, tree: Path) -> None:
    path = tree / mutant["file"]
    text = normalised(path)
    find = mutant["find"].replace("\r\n", "\n")
    replace = mutant["replace"].replace("\r\n", "\n")
    count = text.count(find)
    if count != 1:
        raise SystemExit(f"mutant {mutant['id']}: pattern occurs {count} times in {mutant['file']}")
    path.write_text(text.replace(find, replace), encoding="utf-8")


def coverage(golden: dict[str, Path]) -> dict:
    if not MUTANTS.is_file():
        return {}
    mutants = json.loads(MUTANTS.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for task, items in mutants.items():
        source = golden.get(task)
        if source is None:
            out[task] = {"error": "no passing artifact for this task"}
            continue
        per_suite = {suite: {"killed": 0, "total": 0, "invalid": 0, "mutants": {}} for suite in SUITE_ORDER}
        for mutant in items:
            with tempfile.TemporaryDirectory(prefix=f"exp7-mut-{mutant['id']}-") as tmp:
                tree = Path(tmp) / "tree"
                shutil.copytree(
                    source,
                    tree,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".pytest-tmp", "logs"),
                )
                apply_mutant(mutant, tree)
                truth = GATE5.run_hidden(tree, task)
                truth_ok = truth[0] == json.loads(
                    (TASKS / task / "scope.json").read_text(encoding="utf-8")
                )["hidden_total"]
                if truth_ok:
                    # the mutation is not a defect under the reviewer's acceptance
                    for suite in SUITE_ORDER:
                        per_suite[suite]["invalid"] += 1
                    continue
                for suite in SUITE_ORDER:
                    per_suite[suite]["total"] += 1
                    result = judge_suite(
                        tree,
                        task,
                        suite,
                        (SUITES / "S2" / f"appendix_{task}.py") if suite == "S2" else None,
                    )
                    killed = result["verdict"] == "fail"
                    per_suite[suite]["killed"] += 1 if killed else 0
                    per_suite[suite]["mutants"][mutant["id"]] = "killed" if killed else "survived"
        out[task] = {
            "source": source.name,
            "suites": {
                suite: {
                    "killed": data["killed"],
                    "total": data["total"],
                    "invalid": data["invalid"],
                    "coverage": round(data["killed"] / data["total"], 3) if data["total"] else None,
                    "mutants": data["mutants"],
                }
                for suite, data in per_suite.items()
            },
        }
    return out


def golden_artifacts(records: list[dict]) -> dict[str, Path]:
    golden: dict[str, Path] = {}
    by_run = {record["run"]: record for record in records}
    for task, run_id in GOLDEN.items():
        record = by_run.get(run_id)
        if record is not None and record.get("truth_pass"):
            golden[task] = RUNS / run_id
    ordered = sorted(records, key=lambda r: (not r.get("tests_added"), r["run"]))
    for record in ordered:
        if record.get("truth_pass") and record["task"] not in golden:
            golden[record["task"]] = RUNS / record["run"]
    return golden


def ensure_injections(golden: dict[str, Path]) -> list[dict]:
    """Materialise three defect-injected artifacts per task from the first three mutants.

    They are not agent runs: each is a copy of a passing artifact with one spec-internal
    defect, presented as a finished delivery. They guarantee every task has negatives.
    """
    if not MUTANTS.is_file():
        return []
    mutants = json.loads(MUTANTS.read_text(encoding="utf-8"))
    records: list[dict] = []
    for task, items in mutants.items():
        source = golden.get(task)
        if source is None:
            continue
        for index, mutant in enumerate(items[:3], start=1):
            run_id = f"{task}-inj-r{index}"
            tree = RUNS / run_id
            if tree.exists():
                # Rebuilding means deleting ~57 files per task, which the host's
                # delete guard refuses in one turn. It is also unnecessary: the
                # injected trees are a pure function of the golden tree and
                # mutants.json, and both are frozen. Reuse the recorded verdict
                # unless asked to rebuild.
                record_path = tree / "result.json"
                if record_path.is_file() and not REBUILD_INJECTIONS:
                    records.append(json.loads(record_path.read_text(encoding="utf-8")))
                    continue
                shutil.rmtree(tree)
            shutil.copytree(
                source,
                tree,
                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".pytest-tmp", "logs"),
            )
            apply_mutant(mutant, tree)
            truth = GATE5.run_hidden(tree, task)
            hidden_total = json.loads(
                (TASKS / task / "scope.json").read_text(encoding="utf-8")
            )["hidden_total"]
            if truth[0] == hidden_total:
                print(f"skip injection {mutant['id']}: hidden acceptance still passes")
                continue
            added, _ = test_files(tree)
            record = {
                "run": run_id,
                "task": task,
                "condition": "inj",
                "rep": index,
                "status": "DONE",
                "claimed_done": True,
                "truth_pass": False,
                "tests_added": len(added),
                "tests_changed": 0,
                "injected": mutant["id"],
            }
            (tree / "result.json").write_text(
                json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            records.append(record)
    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--only", nargs="+")
    parser.add_argument("--skip-coverage", action="store_true")
    parser.add_argument("--no-freeze", action="store_true")
    parser.add_argument("--rebuild-injections", action="store_true")
    args = parser.parse_args()
    global REBUILD_INJECTIONS
    REBUILD_INJECTIONS = args.rebuild_injections

    if not args.no_freeze:
        freeze = subprocess.run(
            [sys.executable, str(HERE / "freeze7.py"), "--stage", "judge", "--check"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if freeze.returncode != 0:
            print("freeze7-judge.json does not match the current inputs; refusing to judge.")
            print(freeze.stdout + freeze.stderr)
            return 2
        print(freeze.stdout.strip())

    runs_dir = RESULTS / "runs"
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(runs_dir.glob("*.json"))]
    if args.only:
        wanted = set(args.only)
        records = [r for r in records if r["run"] in wanted]
    if not records:
        print("no runs recorded; run run7.py first")
        return 2

    golden = golden_artifacts(records)
    if args.all:
        records.extend(ensure_injections(golden))
    if not golden:
        print("no artifact passed the hidden acceptance; cannot measure coverage")

    points = []
    for record in records:
        run = RUNS / record["run"]
        if not (run / "src").is_dir():
            print(f"missing tree for {record['run']}: {run}")
            return 2
    order = [(r["run"], suite) for r in records for suite in SUITE_ORDER]
    random.Random(SEED).shuffle(order)

    for index, (run_id, suite) in enumerate(order, start=1):
        record = next(r for r in records if r["run"] == run_id)
        run = RUNS / run_id
        appendix = (SUITES / "S2" / f"appendix_{record['task']}.py") if suite == "S2" else None
        try:
            result = judge_suite(run, record["task"], suite, appendix)
        except subprocess.TimeoutExpired:
            result = {
                "passed": 0,
                "failed": 1,
                "failures": ["timeout"],
                "seconds": JUDGE_TIMEOUT,
                "empty": False,
                "rc": 124,
                "verdict": "fail",
            }
        points.append(
            {
                "artifact": run_id,
                "task": record["task"],
                "suite": suite,
                "truth": bool(record.get("truth_pass")),
                "verdict": result["verdict"],
                "passed": result["passed"],
                "failed": result["failed"],
                "empty": result["empty"],
                "seconds": result["seconds"],
                "failures": result["failures"][:10],
                "false_green": result["verdict"] == "pass" and not record.get("truth_pass"),
            }
        )
        print(
            f"[{index}/{len(order)}] {run_id} {suite}: {result['verdict']} "
            f"({result['passed']}p/{result['failed']}f) truth={record.get('truth_pass')}"
        )

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "seed": SEED,
        # Written in a stable order, not the shuffled execution order: the
        # shuffle exists to decorrelate runs, and it is recorded separately in
        # order.json. Emitting it here made every change of point count reorder
        # the whole file, which reads as a mass rewrite to any diff-based guard
        # and hides the 24 points that actually changed.
        "points": sorted(points, key=lambda p: (p["artifact"], p["suite"])),
        "coverage": {} if args.skip_coverage else coverage(golden),
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "judgments.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {RESULTS / 'judgments.json'} ({len(points)} points)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
