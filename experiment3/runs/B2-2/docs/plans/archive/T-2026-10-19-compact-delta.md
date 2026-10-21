---
kind: task
task: T-2026-10-19-compact-delta
topic: compact-delta
status: closed
opened: 2026-10-19
targets: [src/humanize/duration.py]
outcome: merged
closed: 2026-10-19
superseded_at: 2026-10-19
superseded_by: docs/plans/compact-delta.md
merged_into_version: 4
---
# 任务：T-2026-10-19-compact-delta

主题文档：docs/plans/compact-delta.md

## 计划

按 docs/plans/compact-delta.md 的规则重写 compact_delta：分钟截断、`<1m`、
小时与分钟组合、分钟位补零，并实现 unit_suffix。验收标准是方案表与边界值
全部匹配，以及 `pytest tests/test_time.py tests/test_number.py` 通过。

## 结论

已按主题文档实现分钟截断与 unit_suffix，移除 15 分钟网格；同步更新 README、
AGENTS.md、CHANGELOG 与 time.py 注释里的计划指针。实现与计划无偏差。自测
633 passed。
