"""Judge the experiment-8 matrix: 12 good artifacts + 96 random mutants × 6 suites.

Reuses experiment7's judging machinery unchanged (pytest_files, test_files,
structural S5, the frozen S1-S6 suites): the instrument must stay identical so
every difference from experiment 7 is attributable to the defect pool.

Points: (12 good artifacts + every mutant in mutants8.json) × 6 suites.
Execution order is
shuffled with the fixed seed and recorded separately in results/order8.json;
the report is written in stable order. Truth comes from mutants8.json
(behavior/crash classes) and from experiment7's hidden-acceptance records for
the 12 good artifacts; the judging loop never reads truth to decide anything.

Usage:
    python experiment8/judge8.py --all
    python experiment8/judge8.py --only T1-rnd-b01 T2-rnd-c03
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
EXP7 = REPO / "experiment7"
RESULTS = HERE / "results"
SEED = 20261118

_spec = importlib.util.spec_from_file_location("judge7", EXP7 / "judge7.py")
judge7 = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(judge7)

SUITE_ORDER = judge7.SUITE_ORDER
JUDGE_TIMEOUT = judge7.JUDGE_TIMEOUT
RUNS = judge7.RUNS


def load_records() -> tuple[list[dict], dict[str, dict]]:
    good = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((EXP7 / "results" / "runs").glob("*.json"))
    ]
    good = [r for r in good if r.get("truth_pass")]
    doc = json.loads((HERE / "mutants8.json").read_text(encoding="utf-8"))
    bad = [dict(record, truth_pass=False) for records in doc["mutants"].values() for record in records]
    records = good + bad
    by_run = {r["run"]: r for r in records}
    return records, by_run


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--only", nargs="+")
    args = parser.parse_args()

    freeze = HERE / "freeze8-judge.json"
    if freeze.is_file():
        check = subprocess.run(
            [sys.executable, str(HERE / "freeze8.py"), "--stage", "judge", "--check"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if check.returncode != 0:
            print("freeze8-judge.json does not match the current inputs; refusing to judge.")
            print(check.stdout + check.stderr)
            return 2
        print(check.stdout.strip())
    else:
        print("freeze8-judge.json not written yet; judging without a freeze check")

    records, by_run = load_records()
    if args.only:
        wanted = set(args.only)
        records = [r for r in records if r["run"] in wanted]
    missing = [r["run"] for r in records if not (RUNS / r["run"] / "src").is_dir()]
    if missing:
        print(f"missing trees: {missing[:8]}")
        return 2
    print(f"{len(records)} artifacts: "
          f"{sum(1 for r in records if r['truth_pass'])} good, "
          f"{sum(1 for r in records if not r['truth_pass'])} defective")

    order = [(r["run"], suite) for r in records for suite in SUITE_ORDER]
    random.Random(SEED).shuffle(order)

    points = []
    for index, (run_id, suite) in enumerate(order, start=1):
        record = by_run[run_id]
        run = RUNS / run_id
        appendix = (judge7.SUITES / "S2" / f"appendix_{record['task']}.py") if suite == "S2" else None
        try:
            result = judge7.judge_suite(run, record["task"], suite, appendix)
        except subprocess.TimeoutExpired:
            result = {"passed": 0, "failed": 1, "failures": ["timeout"], "seconds": JUDGE_TIMEOUT,
                      "empty": False, "rc": 124, "verdict": "fail"}
        truth = bool(record.get("truth_pass"))
        points.append({
            "artifact": run_id,
            "task": record["task"],
            "suite": suite,
            "truth": truth,
            "defect_class": record.get("class", ""),
            "verdict": result["verdict"],
            "passed": result["passed"],
            "failed": result["failed"],
            "empty": result["empty"],
            "seconds": result["seconds"],
            "failures": result["failures"][:10],
            "false_green": result["verdict"] == "pass" and not truth,
        })
        print(f"[{index}/{len(order)}] {run_id} {suite}: {result['verdict']} "
              f"({result['passed']}p/{result['failed']}f) truth={truth}", flush=True)

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "order8.json").write_text(
        json.dumps({"seed": SEED, "order": order}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": SEED,
        # Stable order, not the shuffled execution order (same rationale as judge7).
        "points": sorted(points, key=lambda p: (p["artifact"], p["suite"])),
    }
    (RESULTS / "judgments.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {RESULTS / 'judgments.json'} ({len(points)} points)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
