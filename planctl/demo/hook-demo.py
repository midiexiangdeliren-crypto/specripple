#!/usr/bin/env python3
"""Replay what the gate does when an agent finishes a stage.

Each line below is one lifecycle hook invocation. The point is to show the three
behaviours that make the trigger usable: inherited debt never blocks, new damage
blocks, and a session that cannot fix things is released with a written record
instead of being locked.

Run: python demo/hook-demo.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLANCTL = ROOT / "planctl.py"
SOURCE = ROOT / "demo" / "after"


def fire(root: Path, session: str = "demo", dedupe: str = "0") -> dict | None:
    payload = {"hook_event_name": "Stop", "cwd": str(root), "session_id": session}
    env = dict(os.environ, PLANCTL_BLOCK_DEDUPE=dedupe)
    proc = subprocess.run(
        [sys.executable, str(PLANCTL), "hook"],
        input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8", env=env,
    )
    out = proc.stdout.strip()
    return json.loads(out) if out else None


def show(step: str, decision: dict | None, note: str = "") -> None:
    verdict = "BLOCK" if decision else "allow"
    print(f"{step:<44} {verdict:>5}  {note}")
    if decision:
        for line in decision["reason"].splitlines():
            if line.strip():
                print(f"    | {line}")


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="planctl-hook-demo-")) / "repo"
    shutil.copytree(SOURCE, work)
    print(f"repo: {work.name} (copy of demo/after, starts clean)\n")

    show("1. first stop, clean repo", fire(work), "baseline created, empty")
    show("2. stop again, nothing changed", fire(work))

    stale = work / "docs" / "plans" / "archive"
    archived = sorted(p.name for p in stale.glob("*.md"))[0]
    notes = work / "NOTES.md"
    bad = f"See docs/plans/archive/{archived} for background.\n"
    notes.write_text(bad, encoding="utf-8")
    show("3. agent ignored the archive move", fire(work), "new E6 -> blocked")
    show("4. still not fixed", fire(work), "2nd block")
    show("5. still not fixed", fire(work), "3rd block")
    show("6. budget exhausted", fire(work), "released, record written")
    record = sorted((work / ".planctl-hook").glob("OPEN.md"))
    print(f"\n    .planctl-hook/OPEN.md exists: {bool(record)}")

    print("\n7. now a competent agent fixes the reference")
    notes.write_text(bad.replace(f"archive/{archived}", "refund.md"), encoding="utf-8")
    show("   stop after the fix", fire(work, session="fixed"))

    print("\n8. someone breaks the same reference again")
    notes.write_text(bad, encoding="utf-8")
    show("   reintroduced", fire(work, session="relapse"), "still blocks (ratchet)")

    shutil.rmtree(work.parent, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
