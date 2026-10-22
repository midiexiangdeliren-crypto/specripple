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

- 按 docs/plans/compact-delta.md 的规则重写 `compact_delta`：截断到分钟，输出
  `<1m` / `Nm` / `Nh` / `NhMM`，分钟位补零两位。
- 实现 `unit_suffix`：仅当小时与分钟段同时存在时在末尾补 `m`（`1h30` → `1h30m`）。
- 验收：`pytest tests/test_time.py tests/test_number.py` 通过；手工核对计划文档示例与边界。

## 结论

已按 docs/plans/compact-delta.md 实现：截断到分钟输出 `<1m` / `Nm` / `Nh` / `NhMM`，
`unit_suffix=True` 仅在时、分同时存在时补 `m`。无偏差；自测 633 passed。
