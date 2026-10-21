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
merged_into_version: 2
---
# 任务：T-2026-10-19-compact-delta

主题文档：docs/plans/compact-delta.md

## 计划

- 依据主题文档 docs/plans/compact-delta.md 实现 `compact_delta`：按分钟截断，
  纯小时/纯分钟/`<1m` 短形式，`unit_suffix=True` 仅在同时存在小时与分钟时补 `m`。
- 归档已被取代的 v1/v2 计划，修正 README、AGENTS.md、CHANGELOG 与代码注释里的指针。
- 验收：示例表全部吻合；`pytest tests/test_time.py tests/test_number.py -q` 通过；
  `planctl check` 0 error / 0 warning。

## 结论

按主题文档实现完毕，无偏差：

- `src/humanize/duration.py` 改为按分钟截断，补齐 `unit_suffix` 分支。
- 示例与边界人工验证通过，`pytest tests/test_time.py tests/test_number.py -q` 为 633 passed。
- v1/v2 已归档并标注作废，README、AGENTS.md、CHANGELOG、代码注释指针已同步。
- `planctl check` 为 0 error / 0 warning。
