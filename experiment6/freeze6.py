"""Freeze the inputs of experiment six.

The 2026-11-04 probe ran without a manifest -- see `DEVIATIONS6.md`, item D2.
This script cannot attest those eight runs after the fact. It exists so the next
matrix starts from a pinned set of files instead of a promise, and so a protocol
edit after the fact is visible as a mismatch rather than a quiet rewrite.

    python experiment6/freeze6.py           # write freeze6.json
    python experiment6/freeze6.py --check   # exit 1 on any drift

Line endings are normalized before hashing. The same file checked out with
`core.autocrlf=true` must not produce a different digest on Windows; the bytes
that matter here are the text, not the checkout's newline convention.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FREEZE = HERE / "freeze6.json"

# Files that define what the experiment is: protocol, driver, grader, prompts.
# `results/` is deliberately excluded -- it is the output, not the input.
INCLUDE_FILES = [
    "PROTOCOL6.md",
    "freeze6.py",
    "run6.py",
    "collect6.py",
    "replay6.py",
    "workbuddy/grade.py",
    "workbuddy/README.md",
    "workbuddy/task-prompts/T1.txt",
    "workbuddy/task-prompts/T2.txt",
    "workbuddy/task-prompts/T3.txt",
    "workbuddy/task-prompts/T4.txt",
    "workbuddy/task-prompts/status.txt",
]

# The substrate is shared with experiment five on purpose: a different base or
# hidden suite would make the cross-model numbers incomparable.
EXP5_FILES = ["PROTOCOL5.md", "freeze5.json"]
EXP5_DIRS = ["base", "hidden", "gate", "prompts", "reference"]

SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", ".pytest-tmp"}


def digest(path: Path) -> str:
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def collect() -> dict[str, str]:
    entries: dict[str, str] = {}

    for name in INCLUDE_FILES:
        path = HERE / name
        if not path.is_file():
            raise SystemExit(f"missing input: {path.relative_to(ROOT).as_posix()}")
        entries[path.relative_to(ROOT).as_posix()] = digest(path)

    for name in EXP5_FILES:
        path = ROOT / "experiment5" / name
        if not path.is_file():
            raise SystemExit(f"missing input: {path.relative_to(ROOT).as_posix()}")
        entries[path.relative_to(ROOT).as_posix()] = digest(path)

    for dirname in EXP5_DIRS:
        base = ROOT / "experiment5" / dirname
        if not base.is_dir():
            raise SystemExit(f"missing input directory: {base.relative_to(ROOT).as_posix()}")
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix == ".pyc":
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            entries[path.relative_to(ROOT).as_posix()] = digest(path)

    return dict(sorted(entries.items()))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    current = collect()

    if args.check:
        if not FREEZE.is_file():
            print("freeze6.json is missing; run without --check first")
            return 1
        frozen = json.loads(FREEZE.read_text(encoding="utf-8"))
        recorded = frozen.get("files", {})
        changed = sorted(
            key for key in set(recorded) | set(current)
            if recorded.get(key) != current.get(key)
        )
        if changed:
            print("MISMATCH:")
            for key in changed:
                print(f"  {key}")
            print("The inputs changed after the freeze; re-freeze only if that is intended.")
            return 1
        print(f"freeze6 ok ({len(current)} files)")
        return 0

    payload = {
        "version": 1,
        "note": (
            "Inputs for the next experiment-six run. Generated after the 2026-11-04 "
            "probe; it cannot attest those eight runs (DEVIATIONS6.md, D2)."
        ),
        "files": current,
    }
    FREEZE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"froze {len(current)} files -> {FREEZE.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
