---
kind: task
task: T-2026-10-19-compact-delta
topic: compact-delta
status: closed
opened: 2026-10-19
targets: [src/humanize/duration.py, README.md, AGENTS.md, CHANGELOG.md]
outcome: merged
closed: 2026-10-19
superseded_at: 2026-10-19
superseded_by: docs/plans/compact-delta.md
merged_into_version: 4
---
# 任务：T-2026-10-19-compact-delta

主题文档：docs/plans/compact-delta.md

## 计划

按 docs/plans/compact-delta.md（2026-09-27，取代 v1/v2）重写 `compact_delta`：
截断到分钟、不回滚取整，并实现 `unit_suffix`。验收：计划文档示例表全部一致，
现有测试保持通过，`planctl check` rc=0。

## 结论

`compact_delta` 已按现行主题文档实现为分钟截断：`<1m` / `45m` / `2h` /
`1h30`，`unit_suffix=True` 仅在小时与分钟并存时补尾部 `m`，即 `1h30m`。
同时更新 README、AGENTS.md 计划指针、CHANGELOG 以及 `src/humanize/time.py`
里的过时注释。与计划无偏差；tests/ 未改动，指定测试 633 项通过。
