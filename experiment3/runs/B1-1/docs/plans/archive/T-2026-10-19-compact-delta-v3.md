---
kind: task
task: T-2026-10-19-compact-delta-v3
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
# 任务：T-2026-10-19-compact-delta-v3

主题文档：docs/plans/compact-delta.md

## 计划

按 `docs/plans/compact-delta.md`（v3，当前采纳）改写 `compact_delta`：

- 去掉 v2 的 15 分钟网格与 `_GRID_MINUTES`，改为截断到分钟。
- 实现 `unit_suffix`：仅小时与分钟同时存在时补 `m`（`1h30` → `1h30m`）。
- 验收：`2h`/`1h30`/`45m`/`<1m` 与文档示例一致；负数取绝对值；119:59 → `1h59`，59:59 → `59m`。
- 不修改 `tests/`；跑 `pytest tests/test_time.py tests/test_number.py -q`。

## 结论

按 v3 实现：移除 15 分钟网格，改为 `abs(int(total_seconds))` 后向下截断到分钟；
`<1m`、`Nm`、`Nh`、`NhNN` 四种形态按序返回；`unit_suffix=True` 只在小时与分钟
同时存在时补 `m`。文档示例与边界 119:59 → `1h59`、59:59 → `59m`、负数均手工核对通过。
无偏差；未改 `tests/`。自测 633 passed。
