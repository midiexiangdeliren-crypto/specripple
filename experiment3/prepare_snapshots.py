"""Materialise the four condition snapshots.

A  : base as-is, no tool, no discipline
B1 : produced by govern.py (tool shipped inside, docs already governed)
B2 : base + discipline text + tool, docs still messy
C  : same tree as B1, only the prompt differs
"""
from __future__ import annotations

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / "base"
SNAP = HERE / "snapshots"
B1 = SNAP / "B1"
PLANCTL = HERE.parent / "planctl" / "planctl.py"

SNIPPET = (HERE / "govern.py").read_text(encoding="utf-8").split('SNIPPET = """')[1].split('"""')[0]


def fresh(name: str, source: Path) -> Path:
    dst = SNAP / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(source, dst)
    return dst


def add_tool(dst: Path) -> None:
    (dst / "tools").mkdir(exist_ok=True)
    shutil.copy2(PLANCTL, dst / "tools" / "planctl.py")


def main() -> None:
    SNAP.mkdir(exist_ok=True)

    fresh("A", BASE)

    b2 = fresh("B2", BASE)
    agents = b2 / "AGENTS.md"
    agents.write_text(
        agents.read_text(encoding="utf-8").rstrip() + "\n" + SNIPPET,
        encoding="utf-8", newline="\n",
    )
    add_tool(b2)

    add_tool(B1)  # idempotent; govern.py may already have done it
    fresh("C", B1)

    for name in ("A", "B1", "B2", "C"):
        d = SNAP / name
        print(f"{name}: {sum(1 for _ in d.rglob('*') if _.is_file())} files, "
              f"tool={'yes' if (d / 'tools/planctl.py').exists() else 'no'}, "
              f"plans={sorted(p.name for p in (d / 'docs/plans').glob('*.md'))}")


if __name__ == "__main__":
    main()
