"""Freeze the feedback-probe inputs separately from the main matrix."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FREEZE = HERE / "freeze5b.json"
INCLUDE_DIRS = ["base", "tasks", "reference", "hidden", "gate", "feedback"]
INCLUDE_FILES = [
    "PROTOCOL5B.md",
    "feedback5.py",
    "run5.py",
    "prompts/retry.txt",
    "prompts/status.txt",
]
SKIP_PARTS = {".pytest-tmp", ".pytest_cache", "__pycache__", ".git"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect() -> dict[str, str]:
    entries: dict[str, str] = {}
    for name in INCLUDE_FILES:
        entries[name] = sha(HERE / name)
    for dirname in INCLUDE_DIRS:
        for path in sorted((HERE / dirname).rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(HERE)
            if any(part in SKIP_PARTS for part in rel.parts) or path.suffix == ".pyc":
                continue
            entries[rel.as_posix()] = sha(path)
    return entries


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    current = collect()
    if args.check:
        if not FREEZE.is_file():
            print("freeze5b.json is missing")
            return 1
        frozen = json.loads(FREEZE.read_text(encoding="utf-8"))
        changed = sorted(
            key for key in set(frozen) | set(current) if frozen.get(key) != current.get(key)
        )
        if changed:
            print("MISMATCH:")
            for key in changed:
                print(f"  {key}")
            return 1
        print(f"freeze5b ok ({len(current)} files)")
        return 0
    FREEZE.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"froze {len(current)} files -> {FREEZE.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
