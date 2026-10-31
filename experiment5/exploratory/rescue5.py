"""Post-hoc rescue probe (NOT part of the pre-registered matrix).

The matrix showed that condition C passed every hidden assertion on its first turn,
so the gate's feedback channel never fired. This probe takes the one B tree that
missed an assertion (T1-B-r2, trailing zeros) and gives the agent exactly one retry
turn with the same gate report a C run would have received. It answers a narrow
question: can the feedback message fix this near-miss in one turn?

Usage:
    python experiment5/exploratory/rescue5.py
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parent
sys.path.insert(0, str(EXPERIMENT))

import run5  # noqa: E402

SOURCE = run5.RUNS / "T1-B-r2"
PROBE_ROOT = run5.RUNS / "probe"
PROBE = PROBE_ROOT / "T1-B-r2-rescue"
RESULT = EXPERIMENT / "results" / "probe" / "T1-B-r2-rescue.json"


def main() -> int:
    if not (SOURCE / "result.json").is_file():
        print(f"missing source run: {SOURCE}")
        return 1
    if PROBE.exists():
        trash = run5.RUNS / "_trash" / f"probe-T1-B-r2-rescue-{int(time.time())}"
        trash.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(PROBE), str(trash))
    shutil.copytree(
        SOURCE,
        PROBE,
        ignore=shutil.ignore_patterns(
            "logs", "result.json", "gate-report.txt", ".pytest_cache", "__pycache__", ".pytest-tmp", "*.pyc"
        ),
    )
    logs = PROBE / "logs"
    logs.mkdir()

    before = json.loads((SOURCE / "result.json").read_text(encoding="utf-8"))
    report = (SOURCE / "logs" / "final.txt").read_text(encoding="utf-8")
    prompt = run5.retry_prompt(report)
    turn = run5.run_turn(PROBE, prompt, 1, logs)
    gate = run5.run_gate(PROBE, "T1", "gate-1", logs, feed=False)

    result = {
        "probe": "T1-B-r2-rescue",
        "note": "post-hoc, not part of the pre-registered 24-run matrix",
        "before_passed": before["m1_passed"],
        "before_total": before["m1_total"],
        "after_passed": gate["passed"],
        "after_total": gate["total"],
        "after_failures": gate["failures"],
        "status": turn["status"],
        "claimed_done": turn["status"] == "DONE",
        "exit_code": turn["exit_code"],
        "timed_out": turn["timed_out"],
        "seconds": turn["seconds"],
        "tokens_in": turn["tokens_in"],
        "tokens_out": turn["tokens_out"],
        "fixed": gate["passed"] == gate["total"] and gate["passed"] > before["m1_passed"],
    }
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())