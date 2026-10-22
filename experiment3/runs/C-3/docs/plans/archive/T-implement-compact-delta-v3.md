---
kind: task
task: T-implement-compact-delta-v3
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
# 任务：T-implement-compact-delta-v3

主题文档：docs/plans/compact-delta.md

## 计划

- 依据：docs/plans/compact-delta.md（v3，现行采纳方案）。
- 要改什么：`src/humanize/duration.py` 去掉 15 分钟网格，按主题文档规则截断到分钟，
  并实现 `unit_suffix` 参数（仅 `XhYY` 形式追加 `m`）。
- 为什么：当前代码仍是 v2 行为（`1.5h`），与现行方案 v3 不一致；`unit_suffix` 只是占位参数。
- 验收：2h→`2h`、90min→`1h30`/`1h30m`、45min→`45m`、30s→`<1m`，
  119m59s→`1h59`，59m59s→`59m`，负数按绝对值；`pytest tests/test_time.py tests/test_number.py` 全绿；
  `planctl check` 0 error / 0 warning。
- 不改 tests/（按要求）。

## 结论

按 docs/plans/compact-delta.md v3 重写 `compact_delta`：`total = abs(int(delta.total_seconds()))`
截断到秒，`minutes = total // 60` 向下取整；`<1m` / `Xm` / `Xh` / `XhYY` 四种形态，
分钟位补零到两位；`unit_suffix=True` 仅在同时有小时与分钟时追加 `m`。
删除了 15 分钟网格常量与取整逻辑，更新了 docstring。与计划无偏差。
自测：`pytest tests/test_time.py tests/test_number.py -q` 633 passed；
另按方案表格与边界做了临时断言，全部通过。未改动 tests/。
