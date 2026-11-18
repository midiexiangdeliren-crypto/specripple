"""Freeze the experiment 8 inputs in two stages.

Run stage (before generating the mutant pool): protocol, mutator, probe runner,
probe battery, and the reused experiment-7 instrument (suites + golden records).
Judge stage (before judging): judge/collect scripts, the generated mutants8.json,
and the probe battery again (it defines the crash-class cut).

Line endings are normalised to LF before hashing so a Windows checkout does not
change the digests.

Usage:
    python experiment8/freeze8.py --stage run --write
    python experiment8/freeze8.py --stage run --check
    python experiment8/freeze8.py --stage judge --write
    python experiment8/freeze8.py --stage judge --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

RUN_FILES = [
    "experiment8/PROTOCOL8.md",
    "experiment8/freeze8.py",
    "experiment8/make_mutants8.py",
    "experiment8/probe_runner.py",
    "experiment8/probes.json",
    "experiment7/PROTOCOL7.md",
    "experiment7/freeze7.py",
    "experiment7/suites/S2/appendix_T1.py",
    "experiment7/suites/S2/appendix_T2.py",
    "experiment7/suites/S2/appendix_T3.py",
    "experiment7/suites/S2/appendix_T4.py",
    "experiment7/suites/S3/T1.py",
    "experiment7/suites/S3/T2.py",
    "experiment7/suites/S3/T3.py",
    "experiment7/suites/S3/T4.py",
    "experiment7/suites/S4/T1.py",
    "experiment7/suites/S4/T2.py",
    "experiment7/suites/S4/T3.py",
    "experiment7/suites/S4/T4.py",
    "experiment7/suites/S6/T1.py",
    "experiment7/suites/S6/T2.py",
    "experiment7/suites/S6/T3.py",
    "experiment7/suites/S6/T4.py",
]

JUDGE_FILES = RUN_FILES + [
    "experiment8/judge8.py",
    "experiment8/collect8.py",
    "experiment8/mutants8.json",
]

GLOBS = {
    "run": [
        ("experiment7/results/runs/*.json", set()),
        ("experiment5/tasks/*/spec.md", set()),
        ("experiment5/tasks/*/scope.json", set()),
    ],
    "judge": [
        ("experiment7/results/runs/*.json", set()),
        ("experiment5/tasks/*/spec.md", set()),
        ("experiment5/tasks/*/scope.json", set()),
    ],
}

TARGETS = {
    "run": HERE / "freeze8-run.json",
    "judge": HERE / "freeze8-judge.json",
}


def normalise(path: Path) -> bytes:
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return data


def digest(path: Path) -> str:
    return hashlib.sha256(normalise(path)).hexdigest()


def collect(stage: str) -> dict[str, str]:
    digests: dict[str, str] = {}
    for name in RUN_FILES if stage == "run" else JUDGE_FILES:
        path = REPO / name
        if not path.is_file():
            raise SystemExit(f"freeze8: missing input file {name}")
        digests[name] = digest(path)
    for pattern, _excludes in GLOBS[stage]:
        for path in sorted(REPO.glob(pattern)):
            name = path.relative_to(REPO).as_posix()
            digests[name] = digest(path)
    return digests


def write(stage: str) -> int:
    payload = {
        "stage": stage,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "digests": collect(stage),
    }
    TARGETS[stage].write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {TARGETS[stage].name} ({len(payload['digests'])} files)")
    return 0


def check(stage: str) -> int:
    target = TARGETS[stage]
    if not target.is_file():
        print(f"{target.name} is missing; run --stage {stage} --write first")
        return 2
    recorded = json.loads(target.read_text(encoding="utf-8"))
    current = collect(stage)
    stale = sorted(name for name, sha in current.items() if recorded["digests"].get(name) != sha)
    extra = sorted(name for name in recorded["digests"] if name not in current)
    if stale or extra:
        print(f"{target.name} is stale:")
        for name in stale[:10]:
            print(f"  changed: {name}")
        for name in extra[:10]:
            print(f"  removed: {name}")
        return 1
    print(f"{target.name}: {len(current)} inputs verified")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["run", "judge"], required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    return write(args.stage) if args.write else check(args.stage)


if __name__ == "__main__":
    sys.exit(main())
