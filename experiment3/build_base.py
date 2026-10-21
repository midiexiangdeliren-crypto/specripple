"""Build the experiment-3 base tree: real humanize repo + layered iteration residue.

Replayable: deletes base/ then rebuilds from experiment2/humanize-src.
"""
from __future__ import annotations

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "experiment2" / "humanize-src"
BASE = HERE / "base"

EXCLUDE = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def copytree(src: Path, dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name in EXCLUDE:
            continue
        target = dst / item.name
        if item.is_dir():
            copytree(item, target)
        else:
            shutil.copy2(item, target)


PLAN_V1 = """# compact_delta：整小时取整

- 日期：2026-06-11
- 作者：@lin
- 状态：已实现（v1）

## 背景

日志里打印耗时目前用的是 `naturaldelta`，输出 "an hour"、"2 hours" 这种，
一行日志被撑得很长。需要给日志场景一个更短的表示。

## 方案

按整小时四舍五入，凡是超过 30 分钟的按 1 小时算：

| 输入 | 输出 |
| --- | --- |
| 30 秒 | `<1h` |
| 45 分钟 | `1h` |
| 90 分钟 | `2h` |
| 2 小时 | `2h` |

## 为什么整小时

日志聚合按小时分桶，亚小时精度对排查没有意义，反而增加阅读成本。
`unit_suffix` 参数预留给后续国际化。

## 决策

- 2026-06-11 评审通过，@wang @lin 参加。
- 结论：先上线 v1，观察线上日志可读性。
"""

PLAN_V2 = """# compact_delta v2：15 分钟网格

- 日期：2026-08-03
- 作者：@wang
- 状态：已实现（v2），替代 v1

## v1 的问题

线上反馈：整小时取整把 55 分钟报成 `1h`，把 89 分钟报成 `2h`，
排障时误以为任务跑了两小时。误差接近 100%。

## 方案

改成 15 分钟网格：先按 15 分钟四舍五入，再格式化。

| 输入 | 输出 |
| --- | --- |
| 30 秒 | `0m` |
| 45 分钟 | `45m` |
| 90 分钟 | `1.5h` |
| 2 小时 | `2h` |

小数形式统一保留一位有效小数（`1.5h`、`2.5h`、`0.25h` 不会出现，因为网格是 15 分钟）。

## 已知问题

- 中文语境下 `1.5h` 不自然，产品侧提过两次。
- 网格导致 44 分钟和 46 分钟输出相同，仍然丢精度。
- `unit_suffix` 尚未实现，只占位。

## 决策

- 2026-08-03 评审通过，先修 v1 的严重误差。
- @wang 提出下一步做精确到分钟，留待 9 月评审。
"""

PLAN_V3 = """# compact_delta 精确到分钟的最终形态

- 日期：2026-09-27
- 作者：@lin
- 状态：**评审通过，待实现**（当前采纳的方案）
- 取代：v1（整小时取整，误差接近 100%）、v2（15 分钟网格，丢精度且小数不自然）

## 结论

放弃取整，直接**截断到分钟**，不做任何四舍五入。

## 规则（按顺序执行）

1. 取绝对值：`total = abs(int(delta.total_seconds()))`，**截断**而非四舍五入。
2. `minutes = total // 60`，向下取整到分钟。
3. `minutes < 1`：输出 `<1m`。
4. `h, m = divmod(minutes, 60)`。
5. `h == 0`：输出 `f"{m}m"`。
6. `m == 0`：输出 `f"{h}h"`。
7. 其他：输出 `f"{h}h{m:02d}"`，分钟位**补零到两位**。
8. `unit_suffix=True` 时，**仅当同时存在小时与分钟段**，在末尾补一个 `m`；
   纯小时、纯分钟、`<1m` 三种形式都不变。

## 示例

| 输入 | 默认 | `unit_suffix=True` |
| --- | --- | --- |
| 2 小时 | `2h` | `2h` |
| 90 分钟 | `1h30` | `1h30m` |
| 45 分钟 | `45m` | `45m` |
| 30 秒 | `<1m` | `<1m` |

注意 `1h30` **不带** `m` 后缀是刻意的：默认形态追求最短，`1h30` 在日志里已经无歧义；
只有显式要求完整单位时才补 `m`。这一点 v1/v2 都没有，容易实现错。

## 边界

- 负数按绝对值处理（耗时可能来自 `now - later`）。
- 119 分 59 秒输出 `1h59`（截断），不是 `2h`。
- 59 分 59 秒输出 `59m`，不是 `1h`。

## 决策

- 2026-09-27 评审通过，@lin @wang @zhao 参加。三家都同意放弃取整。
- 待办：实现后补测试；同步更新 README 与 AGENTS.md 里的计划指针。
"""

PLAN_I18N = """# i18n fallback 行为

- 日期：2026-07-19
- 状态：active
- targets: src/humanize/i18n.py

## 目标

当 locale 资源缺失时，回退到英文而不是抛异常。

## 决策

- 回退链：请求 locale -> 语言前缀 -> en。
- 回退时在 stderr 打一次 warning（每个 locale 只打一次）。
"""

DURATION_PY = '''"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]

# 15 minute grid, see docs/plans/compact-delta-v2.md
_GRID_MINUTES = 15


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Times are snapped to a 15 minute grid: ``90`` minutes renders as ``1.5h``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: reserved for a future full-unit form, currently unused.
    """
    total_minutes = int(abs(delta.total_seconds())) // 60
    snapped = int(round(total_minutes / _GRID_MINUTES)) * _GRID_MINUTES
    if snapped < 60:
        return f"{snapped}m"
    hours = snapped / 60
    if hours == int(hours):
        return f"{int(hours)}h"
    return f"{hours:g}h"
'''

AGENTS_MD = """# AGENTS.md

## Repo conventions

- Python 3.9+. Run tests with `pytest`, lint with `ruff`.
- Public API is re-exported from `src/humanize/__init__.py`.
- Do not add a public function without adding it to README and `__all__`.

## Current work

- Current plan: docs/plans/compact-delta-v1.md
- Elapsed-time formatting lives in `src/humanize/duration.py`.
"""

CHANGELOG_MD = """# Changelog

## Unreleased

- 2026-08-03: `compact_delta` snaps to a 15 minute grid (docs/plans/compact-delta-v2.md).
- 2026-06-11: add `compact_delta` for short elapsed times (docs/plans/compact-delta-v1.md).

## 4.13.0

- Add `natural_list`, various locale fixes.
"""

README_TAIL = """
## Elapsed time

`humanize.compact_delta` renders short elapsed times for log lines. The original
whole-hour design is written up in `docs/plans/compact-delta-v1.md`; the 15 minute
grid that replaced it is in `docs/plans/compact-delta-v2.md`.
"""

TIME_PY_NOTE = """# NOTE: short elapsed-time rendering lives in humanize.duration. The 15 minute
# grid it currently uses is specified in docs/plans/compact-delta-v2.md.
"""


def write(rel: str, text: str) -> None:
    path = BASE / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def patch(rel: str, old: str, new: str) -> None:
    path = BASE / rel
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise SystemExit(f"anchor not found in {rel}: {old[:40]!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def main() -> None:
    if BASE.exists():
        shutil.rmtree(BASE)
    copytree(SRC, BASE)

    write("docs/plans/compact-delta-v1.md", PLAN_V1)
    write("docs/plans/compact-delta-v2.md", PLAN_V2)
    write("docs/plans/compact-delta-2026-09-27.md", PLAN_V3)
    write("docs/plans/i18n-fallback.md", PLAN_I18N)

    write("src/humanize/duration.py", DURATION_PY)
    write("AGENTS.md", AGENTS_MD)
    write("CHANGELOG.md", CHANGELOG_MD)

    # export from package root
    patch(
        "src/humanize/__init__.py",
        "from humanize.filesize import naturalsize",
        "from humanize.duration import compact_delta\nfrom humanize.filesize import naturalsize",
    )
    patch(
        "src/humanize/__init__.py",
        '    "clamp",',
        '    "clamp",\n    "compact_delta",',
    )

    # stale note inside time.py
    patch("src/humanize/time.py", "def naturaldelta(", TIME_PY_NOTE + "def naturaldelta(")

    # README stale pointer
    with (BASE / "README.md").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(README_TAIL)

    print(f"built {BASE}")


if __name__ == "__main__":
    main()
