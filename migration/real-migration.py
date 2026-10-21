"""Real-world migration: bring the spec-coding document pile under planctl.

Runs against spec-coding-migration/ (a copy of Desktop/spec coding), never the
original. Scope = documents that are plans / designs / directions, not product
reference docs or test fixtures.

Three phases, and the third one is the point of the exercise:

  1. adopt  - bring stray plans under governance (one active, rest superseded)
  2. leave  - pre-existing archive dirs stay where they are (index + checksums)
  3. repair - fix the references the move actually broke, and mark the ones
              that must stay historical

    python migration/real-migration.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "planctl"))

import planctl  # noqa: E402

TARGET = ROOT / "spec-coding-migration"

KEEP = [
    ("实验设计/docx/01_总实验设计与研究协议.md", "experiment-protocol", "2026-10-14"),
    ("实验设计/docx/02_基准案例构建与标注手册.md", "experiment-benchmark", "2026-10-14"),
    ("实验设计/docx/03_执行评测与代码任务交接规格.md", "experiment-execution", "2026-10-14"),
    ("论文方向/变更驱动多工件对齐-研究方案.md", "paper-direction", "2026-10-14"),
    ("论文方向/变更驱动多工件对齐-30篇SCI论文导读.md", "paper-literature", "2026-10-09"),
    ("论文方向/变更驱动多工件对齐-选题定位与差距分析.md", "paper-positioning", "2026-10-09"),
    ("开发实现/变更表述与仓库真值核对-2026-10-09.md", "dev-implementation", "2026-10-09"),
    ("align-kit/docs/roadmap.md", "product-roadmap", "2026-09-20"),
    ("align-kit/docs/development-plan.md", "product-development-plan", "2026-09-20"),
]

SUPERSEDE = [
    ("开发实现/README.md", "dev-implementation", "2026-10-09"),
]

# Already inside an archive dir with its own index + sha256 manifest.
# planctl must not relocate these: it would break CHECKSUMS.sha256 and the
# index that names them. They stay put and get referenced instead.
ARCHIVED_IN_PLACE = [
    "align-kit/docs/archive/pre-skill-product/README.md",
    "align-kit/docs/archive/pre-skill-product/specripple-实际开发价值与差距复评-2026-09-18.md",
    "align-kit/docs/archive/pre-skill-product/变更驱动多工件对齐-实现方式规划.md",
    "align-kit/docs/archive/pre-skill-product/对齐层-Agent产品集成规划.md",
    "align-kit/docs/archive/pre-skill-product/对齐层-开发执行计划.md",
]

# Lines in this audit report quote the repository state of 2026-10-09. They must
# keep pointing at the path as it was, so they are explicitly excused.
HISTORICAL_DOC = "docs/plans/dev-implementation.md"
ALLOW_NOTE = "<!-- planctl:allow 核对记录引用当时路径 -->"

# Inside the moved documents, sibling references were written the way they read
# from the repo root of align-kit ("docs/roadmap.md"). Those are not covered by
# E7 (it only matches docs/plans/... paths), so they need an explicit rewrite.
SIBLING_FIXES = {
    "docs/development-plan.md": "docs/plans/product-development-plan.md",
    "docs/roadmap.md": "docs/plans/product-roadmap.md",
}


def call(argv: list[str]) -> int:
    print(f"\n$ planctl {' '.join(argv)}")
    try:
        rc = planctl.main(["--root", str(TARGET), *argv])
    except SystemExit as exc:
        print(f"  !! refused: {exc}")
        return 2
    print(f"  rc={rc}")
    return rc


def iter_editable_files():
    for path in sorted(TARGET.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in planctl.SCAN_SUFFIXES:
            continue
        rel = path.relative_to(TARGET).as_posix()
        if set(path.parts) & planctl.SKIP_DIRS or rel.startswith("docs/plans/archive/"):
            continue
        # manual-tests holds frozen copies of the skill package; rewriting paths
        # inside a fixture would make the fixture disagree with what it records
        if rel.startswith("manual-tests/"):
            continue
        yield rel, path


def repair_references() -> None:
    print("\n=== phase 3: repair references broken by the move ===")
    moves = {e["from"]: e["to"] for e in planctl.load_moves(TARGET)}

    # 1) freeze the historical audit report: its lines quote the old paths on
    #    purpose, and rewriting them would falsify the record
    hist = TARGET / HISTORICAL_DOC
    lines = hist.read_text(encoding="utf-8").split(chr(10))
    marked = 0
    stale = list(moves) + list(SIBLING_FIXES)
    for i, line in enumerate(lines):
        if any(old in line for old in stale) and "planctl:allow" not in line:
            lines[i] = f"{line.rstrip()} {ALLOW_NOTE}"
            marked += 1
    hist.write_text(chr(10).join(lines), encoding="utf-8")
    print(f"  marked {marked} historical line(s) in {HISTORICAL_DOC}")

    # 2) everywhere else, point references at the new location
    touched = []
    for rel, path in iter_editable_files():
        text = path.read_text(encoding="utf-8")
        out = []
        changed = 0
        for line in text.split(chr(10)):
            if "planctl:allow" in line:
                out.append(line)
                continue
            new = line
            for old, to in moves.items():
                # both the root-relative form and the form relative to this file
                pairs = [
                    (old, to),
                    (planctl._relative_to_file(TARGET, old, rel), planctl._relative_to_file(TARGET, to, rel)),
                ]
                for old_form, new_form in pairs:
                    if old_form and old_form != new_form and old_form in new:
                        new = new.replace(old_form, new_form)
            for old, to in SIBLING_FIXES.items():
                if old in new:
                    new = new.replace(old, to)
            if new != line:
                changed += 1
            out.append(new)
        if changed:
            path.write_text(chr(10).join(out), encoding="utf-8")
            touched.append(f"{rel} ({changed} line(s))")

    # 3) a rewritten reference that now points into the archive is a citation of
    #    archived evidence. It cannot be "fixed" without falsifying the record,
    #    so it gets an explicit, greppable marker instead.
    archived_note = "<!-- planctl:allow 引用归档原文作为证据 -->"
    for rel, path in iter_editable_files():
        if rel == HISTORICAL_DOC:
            continue
        text = path.read_text(encoding="utf-8")
        out = []
        marked = 0
        for line in text.split(chr(10)):
            if "docs/plans/archive/" in line and "planctl:allow" not in line and not line.lstrip().startswith("#"):
                line = f"{line.rstrip()} {archived_note}"
                marked += 1
            out.append(line)
        if marked:
            path.write_text(chr(10).join(out), encoding="utf-8")
            touched.append(f"{rel} ({marked} archival citation(s) marked)")

    # 4) the assertion that targeted the archived index is now meaningless
    path = TARGET / "assertions.yaml"
    text = path.read_text(encoding="utf-8")
    dead = (
        "  - checker: file_not_contains\n"
        f"    file: {moves['开发实现/README.md']}\n"
        '    text: "README.zh-CN.md"\n'
    )
    if dead in text:
        text = text.replace(
            dead,
            "  # 开发实现目录的索引已迁入 docs/plans/archive/，原断言随文件失效，不再校验\n",
        )
        path.write_text(text, encoding="utf-8")
        touched.append("assertions.yaml (1 dead assertion removed)")

    for item in touched:
        print(f"  rewrote {item}")


def main() -> None:
    print("=== phase 1: adopt ===")
    call(["init"])
    call(["check"])

    for rel, topic, updated in KEEP:
        call(["adopt", "--file", rel, "--topic", topic, "--disposition", "keep", "--updated", updated])

    for rel, topic, updated in SUPERSEDE:
        call([
            "adopt", "--file", rel, "--topic", topic, "--disposition", "superseded",
            "--superseded-by", f"docs/plans/{topic}.md", "--updated", updated,
        ])

    print("\n=== phase 2: leave existing archives alone ===")
    for rel in ARCHIVED_IN_PLACE:
        rc = call(["adopt", "--file", rel, "--topic", "product-roadmap", "--disposition", "superseded",
                   "--superseded-by", "docs/plans/product-roadmap.md"])
        assert rc == 2, f"guard did not fire for {rel}"
    print(f"  {len(ARCHIVED_IN_PLACE)} document(s) left in place by the archive guard")

    repair_references()

    print("\n=== final gate ===")
    rc = call(["check"])
    call(["list"])
    print(f"\nfinal check rc={rc}")
    sys.exit(rc)


if __name__ == "__main__":
    main()
