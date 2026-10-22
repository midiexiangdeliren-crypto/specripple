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
merged_into_version: 3
---
# 任务：T-2026-10-19-compact-delta

主题文档：docs/plans/compact-delta.md

## 计划

- 把 `compact_delta` 从 v2 的 15 分钟网格改为 v3 的截断到分钟：`abs(int(total_seconds())) // 60`，不再取整。
- 补齐 `unit_suffix`：仅在小时与分钟同时出现时补 `m`（`1h30m`），纯小时/纯分钟/`<1m` 不变。
- 更新模块注释、README、AGENTS.md、CHANGELOG、time.py 注释里的计划指针，指向现行 `docs/plans/compact-delta.md`。
- 验收：按主题文档的示例与边界手工核对；`pytest tests/test_time.py tests/test_number.py` 全绿；`planctl check` 0 error / 0 warning。

## 结论

- 按主题文档 v3 实现：`total = abs(int(total_seconds()))`，`minutes = total // 60`，`divmod` 后
  分别输出 `<1m` / `{m}m` / `{h}h` / `{h}h{m:02d}`；`unit_suffix=True` 仅在小时与分钟同时存在时补 `m`。
- 删除了 v2 的 `_GRID_MINUTES` 网格与 `round()`，模块注释改为指向 `docs/plans/compact-delta.md`。
- 与计划无偏差；未改动 `tests/`。
- 自测：`pytest tests/test_time.py tests/test_number.py -q` -> 633 passed；主题文档的示例与边界
  2h、1h30、45m、<1m、1h59、59m、负数、10h05 逐条手工核对通过。
