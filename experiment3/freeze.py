"""Compute SHA-256 fingerprints of the frozen artefacts."""
from __future__ import annotations

import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts or ".pytest_cache" in p.parts:
            continue
        h.update(p.relative_to(root).as_posix().encode("utf-8"))
        h.update(file_hash(p).encode("utf-8"))
    return h.hexdigest()


if __name__ == "__main__":
    print("base          ", tree_hash(HERE / "base"))
    print("grade3.py     ", file_hash(HERE / "grader" / "grade3.py"))
    print("refscan.py    ", file_hash(HERE / "grader" / "refscan.py"))
    print("protocol3.md  ", file_hash(HERE / "protocol3.md"))
