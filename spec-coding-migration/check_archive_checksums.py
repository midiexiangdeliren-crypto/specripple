"""Pin: archived pre-skill-product bodies must stay byte-frozen and match their manifest.

Two independent checks per archived file:
  1. sha256 equals the value recorded in CHECKSUMS.sha256 (frozen baseline, 2026-10-09).
  2. bytes equal the blob stored in the commit that created the archive (1dd3103), which
     proves nothing was revised after archiving.

Why: the archive README used to claim "sha256 matches the originals". The originals were
sent to the Recycle Bin on 2026-09-20 and are gone, so that claim was unverifiable. This
script replaces it with two claims that can be re-run.

Exit codes: 0 all good, 1 mismatch, 2 missing manifest/file or git unavailable.
Output is ASCII only (Windows GBK console safety); entries are keyed by index.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE_DIR = ROOT / "align-kit" / "docs" / "archive" / "pre-skill-product"
MANIFEST = ARCHIVE_DIR / "CHECKSUMS.sha256"
ARCHIVE_COMMIT = "1dd3103"
REPO = ROOT / "align-kit"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def die(msg: str, code: int) -> None:
    print(f"ERROR: {msg}")
    sys.exit(code)


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def main() -> None:
    if not MANIFEST.is_file():
        die(f"missing manifest {MANIFEST}", 2)

    entries: list[tuple[str, str]] = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        digest, name = line.split(None, 1)
        entries.append((digest.lower(), name.strip().lstrip("*")))

    if not entries:
        die("manifest lists no entries", 2)

    checked = 0
    for idx, (digest, name) in enumerate(entries, start=1):
        path = ARCHIVE_DIR / name
        if not path.is_file():
            die(f"[{idx}] missing archived file", 2)
        data = path.read_bytes()
        got = sha(data)
        if got != digest:
            fail(f"[{idx}] sha256 differs from manifest: {got[:16]} vs {digest[:16]}")

        rel = f"docs/archive/pre-skill-product/{name}"
        proc = subprocess.run(
            ["git", "-C", str(REPO), "show", f"{ARCHIVE_COMMIT}:{rel}"],
            capture_output=True,
        )
        if proc.returncode != 0:
            die(f"[{idx}] git show {ARCHIVE_COMMIT} failed (repo moved or commit rewritten?)", 2)
        if sha(proc.stdout) != got:
            fail(f"[{idx}] bytes differ from the archive commit blob (file was revised post-archival)")
        checked += 1
        print(f"OK [{idx}] sha={got[:16]} size={len(data)} manifest=match commit-{ARCHIVE_COMMIT}=match")

    print(f"ARCHIVE FROZEN: {checked} file(s) match manifest and archive commit")


if __name__ == "__main__":
    main()
