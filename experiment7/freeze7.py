"""Freeze the experiment 7 inputs in two stages.

Run stage (before the twelve agent runs): protocol, run script, Bv prompt, reused task
prompts, base tree and task specs.
Judge stage (before judging): judge/collect scripts, mutation set, assertion sources and
the reviewer's hidden acceptance.

Line endings are normalised to LF before hashing so a Windows checkout does not change
the digests.

Usage:
    python experiment7/freeze7.py --stage run --write
    python experiment7/freeze7.py --stage run --check
    python experiment7/freeze7.py --stage judge --write
    python experiment7/freeze7.py --stage judge --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
EXP5 = REPO / "experiment5"

RUN_FILES = [
    "experiment7/PROTOCOL7.md",
    "experiment7/run7.py",
    "experiment7/freeze7.py",
    "experiment7/prompts/Bv.txt",
    "experiment5/prompts/T1.txt",
    "experiment5/prompts/T2.txt",
    "experiment5/prompts/T3.txt",
    "experiment5/prompts/T4.txt",
    "experiment5/prompts/with-spec.txt",
    "experiment5/prompts/status.txt",
]

JUDGE_FILES = [
    "experiment7/PROTOCOL7.md",
    "experiment7/freeze7.py",
    "experiment7/judge7.py",
    "experiment7/collect7.py",
    "experiment7/mutants.json",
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
    "experiment7/prompts/S6.txt",
    "experiment7/make_s6.py",
    "experiment7/results/s6-logs/T1-last.txt",
    "experiment7/results/s6-logs/T2-last.txt",
    "experiment7/results/s6-logs/T3-last.txt",
    "experiment7/results/s6-logs/T4-last.txt",
]

GLOBS = {
    "run": [
        ("experiment5/base/**/*", {"__pycache__", ".pytest_cache", ".pytest-tmp"}),
        ("experiment5/tasks/*/spec.md", set()),
        ("experiment5/tasks/*/scope.json", set()),
    ],
    "judge": [
        ("experiment5/hidden/test_t*.py", set()),
        ("experiment5/tasks/*/scope.json", set()),
    ],
}

TARGET = {"run": HERE / "freeze7-run.json", "judge": HERE / "freeze7-judge.json"}


def normalise(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def digest(path: Path) -> str:
    return hashlib.sha256(normalise(path)).hexdigest()


def collect(stage: str) -> dict[str, str]:
    files: dict[str, str] = {}
    for rel in RUN_FILES if stage == "run" else JUDGE_FILES:
        path = REPO / rel
        if not path.is_file():
            raise SystemExit(f"missing frozen input: {rel}")
        files[rel.replace("\\", "/")] = digest(path)
    for pattern, skip in GLOBS[stage]:
        for path in sorted(REPO.glob(pattern)):
            if not path.is_file():
                continue
            if any(part in skip for part in path.relative_to(REPO).parts):
                continue
            rel = path.relative_to(REPO).as_posix()
            if rel not in files:
                files[rel] = digest(path)
    return dict(sorted(files.items()))


def write(stage: str) -> int:
    payload = {
        "stage": stage,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "normalisation": "crlf->lf",
        "files": collect(stage),
    }
    target = TARGET[stage]
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {target} ({len(payload['files'])} files)")
    return 0


def check(stage: str) -> int:
    target = TARGET[stage]
    if not target.is_file():
        print(f"{target.name} is missing; run --stage {stage} --write first")
        return 1
    frozen = json.loads(target.read_text(encoding="utf-8"))["files"]
    current = collect(stage)
    missing = sorted(set(frozen) - set(current))
    added = sorted(set(current) - set(frozen))
    changed = sorted(rel for rel in frozen if rel in current and frozen[rel] != current[rel])
    if missing or added or changed:
        for rel in missing:
            print(f"missing: {rel}")
        for rel in added:
            print(f"unexpected: {rel}")
        for rel in changed:
            print(f"changed: {rel}")
        print(f"{target.name} does not match the current inputs")
        return 1
    print(f"{target.name} ok: {len(frozen)} files match")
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
    raise SystemExit(main())
