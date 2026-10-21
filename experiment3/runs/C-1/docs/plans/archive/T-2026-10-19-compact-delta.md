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

依据 `docs/plans/compact-delta.md`（v3）把 `compact_delta` 从 v2 的 15 分钟网格
改为截断到分钟，并实现 `unit_suffix`。

- 取绝对值后截断到分钟，不做四舍五入。
- `<1m` / `{m}m` / `{h}h` / `{h}h{mm}` 四种形态，分钟位补零两位。
- `unit_suffix=True` 仅在同时有小时与分钟段时补末尾 `m`。
- 验收：文档示例表与边界值（119m59s→`1h59`、59m59s→`59m`、负数取绝对值）逐条自测通过；
  `tests/test_time.py`、`tests/test_number.py` 全绿。不修改 tests/。

## 结论

按 `docs/plans/compact-delta.md` 实现：`src/humanize/duration.py` 改为截断到分钟，
四种形态 `<1m` / `{m}m` / `{h}h` / `{h}h{mm}` 且分钟补零两位，`unit_suffix`
仅在小时加分钟形态补 `m`，负数取绝对值；文档示例与边界值自测 14 条全过，
`tests/test_time.py tests/test_number.py` 633 passed。偏差：计划待办里的“补测试”
未执行，因为本轮约束为不修改 `tests/`。
