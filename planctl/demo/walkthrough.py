"""Rebuild demo/after from demo/before and print every gate result.

    python demo/walkthrough.py

This is the honest, reproducible version of the story in README.md: five
contradictory plan documents -> one active topic document + four archives with
pointers -> a task plan that gets closed out.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import planctl  # noqa: E402

BEFORE = HERE / "before"
AFTER = HERE / "after"


def step(title: str, argv: list[str]) -> int:
    print(f"\n### {title}")
    print(f"$ planctl {' '.join(argv)}")
    try:
        rc = planctl.main(["--root", str(AFTER), *argv])
    except SystemExit as exc:  # refusals are part of the story
        print(f"  -> refused: {exc}")
        return 2
    print(f"  -> rc={rc}")
    return rc


def main() -> None:
    if AFTER.exists():
        shutil.rmtree(AFTER)
    shutil.copytree(BEFORE, AFTER)

    step("1. bootstrap the layout", ["init"])
    step("2. the pile-up: five plan documents, none authoritative", ["check"])

    step("3. keep the 2026-09 decision as the single topic document", [
        "adopt", "--file", "docs/plans/refund-fix-2026-09.md",
        "--topic", "refund", "--disposition", "keep", "--targets", "app/refund.py",
        "--updated", "2026-09-28",
    ])
    for name, version, updated in (
        ("refund-notes", "1", "2026-08-20"),
        ("refund-plan", "2", "2026-09-02"),
        ("refund-v2", "3", "2026-09-11"),
        ("refund-redesign", "4", "2026-09-20"),
    ):
        step(f"4. supersede {name}", [
            "adopt", "--file", f"docs/plans/{name}.md", "--topic", "refund",
            "--disposition", "superseded", "--superseded-by", "docs/plans/refund.md",
            "--version", version, "--updated", updated,
        ])

    print("\n### 5. gate after migration (the checker finds the stale code comment)")
    rc = step("check", ["check"])
    if rc == 1:
        code = AFTER / "app/refund.py"
        code.write_text(
            code.read_text(encoding="utf-8").replace("docs/plans/refund-redesign.md", "docs/plans/refund.md"),
            encoding="utf-8",
        )
        print("  ..  fixed app/refund.py: the comment now points at docs/plans/refund.md")

    step("6. gate is clean", ["check"])

    step("7. open a task plan for the code alignment", [
        "new-task", "--topic", "refund", "--task", "T-2026-10-18-align-code",
        "--targets", "app/refund.py",
    ])

    task = AFTER / "docs/plans/tasks/T-2026-10-18-align-code.md"
    text = task.read_text(encoding="utf-8")
    text = text.replace(
        "（要改什么、为什么、验收怎么判）",
        "把 app/refund.py 与主题文档对齐：统一 30 天，去掉按等级分支。",
    )
    text = text.replace(
        "（收工时必须写：实际做了什么、和计划的偏差）",
        "refund_window_days 改为无条件返回 30，删除 tier 分支；与主题文档一致。",
    )
    task.write_text(text, encoding="utf-8")
    (AFTER / "app/refund.py").write_text(
        '"""Refund calculation."""\n\n'
        "# 退款规则见 docs/plans/refund.md\n\n\n"
        "def refund_window_days(tier: str) -> int:\n"
        '    """All tiers share the same 30-day window."""\n'
        "    return 30\n",
        encoding="utf-8",
    )
    print("\n  ..  agent edited app/refund.py and wrote the task conclusion")

    step("8. close the task: merge into the topic, archive the plan", [
        "close", "--task", "T-2026-10-18-align-code", "--outcome", "merged",
        "--summary", "统一 30 天窗口，去掉按等级分支",
    ])
    step("9. final gate", ["check"])
    step("10. what the repository looks like now", ["list"])


if __name__ == "__main__":
    main()
