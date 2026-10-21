"""Pin: the distributed skill package must carry the current repo README.

Context: docs/README wording fixes are green in the repository, but the shipped
copies (dist/specripple/runtime/README.md and the same file inside the skill zip)
are build-time snapshots. A stale package teaches hosts an outdated instruction
even when every assertion in the repo passes, so this check closes that gap.

Exit codes: 0 ok, 1 stale/mismatched package, 2 missing artifact or bad config.
Output is ASCII only (Windows GBK console safety).
"""

from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MEMBER = "specripple/runtime/README.md"
FORBIDDEN = "GitHub release"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def fail(msg: str, code: int = 1) -> None:
    print(f"FAIL: {msg}")
    sys.exit(code)


def main() -> None:
    repo_readme = ROOT / "align-kit" / "README.md"
    dist_dir = ROOT / "align-kit" / "dist" / "specripple"
    zips = sorted((ROOT / "align-kit" / "dist").glob("specripple-skill-v*.zip"))
    if not repo_readme.is_file():
        fail(f"missing repo README at {repo_readme}", 2)
    if not dist_dir.is_dir():
        fail(f"missing built skill dir at {dist_dir}; run `specripple build-skill --out dist --force`", 2)
    if not zips:
        fail("no dist/specripple-skill-v*.zip; run `specripple build-skill --out dist --force`", 2)

    expected = repo_readme.read_bytes()
    checked = 0

    built = dist_dir / "runtime" / "README.md"
    if not built.is_file():
        fail("built package has no runtime/README.md")
    got = built.read_bytes()
    if got != expected:
        fail(f"dist/specripple/runtime/README.md differs from repo README ({sha(got)} vs {sha(expected)})")
    checked += 1

    for zip_path in zips:
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            if MEMBER not in names:
                fail(f"{zip_path.name} does not contain {MEMBER}", 2)
            data = zf.read(MEMBER)
            if data != expected:
                fail(f"{zip_path.name}:{MEMBER} differs from repo README ({sha(data)} vs {sha(expected)})")
            checked += 1

    if FORBIDDEN.encode() in expected:
        fail(f"repo README still contains the phrase {FORBIDDEN!r}; fix the wording first")

    print(f"OK: package README in sync with repo README ({checked} copies checked, {sha(expected)})")


if __name__ == "__main__":
    main()
