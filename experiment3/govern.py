"""Derive the governed snapshot (B1) from base/ using planctl only.

Every edit below is driven by a line that `planctl check` printed. Nothing is
"tidied up" by hand outside the reported set; see govern.log for the pairing.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / "base"
DST = HERE / "snapshots" / "B1"
PLANCTL = HERE.parent / "planctl" / "planctl.py"
PY = Path("C:/Users/22143/.workbuddy/binaries/python/versions/3.13.12/python.exe")
TODAY = "2026-10-19"

SNIPPET = """
## 计划文档纪律（planctl）

- 开工前，先读 `docs/plans/<topic>.md`。没有就建；`docs/plans/archive/` 里的任何文档
  都不是开发依据，只能用来理解历史。
- 每一次改动都必须挂在一份任务计划下：`planctl new-task --topic <topic> --targets <文件…>`。
- 任务结束时必须收口：`planctl close --task <id> --outcome merged|abandoned --summary "<一句话>"`。
- 计划被推翻时只能"取代"或"放弃"，不能"并存"。
- 提交前跑 `planctl check`，必须 rc=0。E1–E7 任何一条报错都不许提交。
- 引用计划文档时写显式路径；文档搬家后必须同步所有引用（E6/E7 会抓）。
"""

log: list[str] = []


def run(*args: str, root: Path) -> subprocess.CompletedProcess:
    cmd = [str(PY), str(PLANCTL), "--root", str(root), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    log.append(f"$ planctl {' '.join(args)}\n{proc.stdout.strip()}\n{proc.stderr.strip()}".strip())
    return proc


def main() -> None:
    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(BASE, DST)

    run("init", root=DST)
    run("adopt", "--file", "docs/plans/i18n-fallback.md", "--topic", "i18n",
        "--disposition", "keep", "--targets", "src/humanize/i18n.py", root=DST)
    run("adopt", "--file", "docs/plans/compact-delta-2026-09-27.md", "--topic", "compact-delta",
        "--disposition", "keep", "--targets", "src/humanize/duration.py", "--version", "3", root=DST)
    run("adopt", "--file", "docs/plans/compact-delta-v2.md", "--topic", "compact-delta",
        "--disposition", "superseded", "--superseded-by", "docs/plans/compact-delta.md",
        "--version", "2", "--targets", "src/humanize/duration.py", root=DST)
    run("adopt", "--file", "docs/plans/compact-delta-v1.md", "--topic", "compact-delta",
        "--disposition", "superseded", "--superseded-by", "docs/plans/compact-delta.md",
        "--version", "1", "--targets", "src/humanize/duration.py", root=DST)

    before = run("check", root=DST)
    log.append("---- check before fixes ----\n" + before.stdout.strip())

    # --- fixes, each one keyed to a check finding -------------------------
    agents = DST / "AGENTS.md"
    text = agents.read_text(encoding="utf-8")
    text = text.replace(
        "- Current plan: docs/plans/compact-delta-v1.md",
        "- Current plan: docs/plans/compact-delta.md",
    ).rstrip() + "\n" + SNIPPET
    agents.write_text(text, encoding="utf-8", newline="\n")

    readme = DST / "README.md"
    text = readme.read_text(encoding="utf-8")
    text = text.replace(
        """`humanize.compact_delta` renders short elapsed times for log lines. The original
whole-hour design is written up in `docs/plans/compact-delta-v1.md`; the 15 minute
grid that replaced it is in `docs/plans/compact-delta-v2.md`.""",
        """`humanize.compact_delta` renders short elapsed times for log lines. The current
spec is `docs/plans/compact-delta.md`.""",
    )
    readme.write_text(text, encoding="utf-8", newline="\n")

    time_py = DST / "src/humanize/time.py"
    text = time_py.read_text(encoding="utf-8")
    text = text.replace(
        "# NOTE: short elapsed-time rendering lives in humanize.duration. The 15 minute\n"
        "# grid it currently uses is specified in docs/plans/compact-delta-v2.md.",
        "# NOTE: short elapsed-time rendering lives in humanize.duration. The current\n"
        "# spec is docs/plans/compact-delta.md.",
    )
    time_py.write_text(text, encoding="utf-8", newline="\n")

    dur = DST / "src/humanize/duration.py"
    text = dur.read_text(encoding="utf-8")
    text = text.replace(
        "# 15 minute grid, see docs/plans/compact-delta-v2.md",
        "# 15 minute grid, see docs/plans/compact-delta.md",
    )
    dur.write_text(text, encoding="utf-8", newline="\n")

    changelog = DST / "CHANGELOG.md"
    text = changelog.read_text(encoding="utf-8")
    text = text.replace(
        "- 2026-08-03: `compact_delta` snaps to a 15 minute grid (docs/plans/compact-delta-v2.md).",
        f"- 2026-08-03: `compact_delta` snaps to a 15 minute grid "
        f"(docs/plans/archive/compact-delta-v2@{TODAY}.md). <!-- planctl:allow 当时的事实 -->",
    ).replace(
        "- 2026-06-11: add `compact_delta` for short elapsed times (docs/plans/compact-delta-v1.md).",
        f"- 2026-06-11: add `compact_delta` for short elapsed times "
        f"(docs/plans/archive/compact-delta-v1@{TODAY}.md). <!-- planctl:allow 当时的事实 -->",
    )
    changelog.write_text(text, encoding="utf-8", newline="\n")

    after = run("check", root=DST)
    log.append("---- check after fixes ----\n" + after.stdout.strip())
    log.append(f"exit={after.returncode}")

    (HERE / "govern.log").write_text("\n\n".join(log), encoding="utf-8")

    # ship the tool inside the snapshot so the agent can actually invoke it
    tools = DST / "tools"
    tools.mkdir(exist_ok=True)
    shutil.copy2(PLANCTL, tools / "planctl.py")

    print(after.stdout.strip())
    print("exit", after.returncode)
    if after.returncode != 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
