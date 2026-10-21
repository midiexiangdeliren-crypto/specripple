---
kind: task
task: T-2026-10-19-compact-delta-minute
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
# 任务：T-2026-10-19-compact-delta-minute

主题文档：docs/plans/compact-delta.md

## 计划

- 实现主题文档 `docs/plans/compact-delta.md` 的现行方案：秒数截断到分钟，不再取整，
  不再使用 15 分钟网格。
- 补齐 `unit_suffix` 参数：仅当小时与分钟段同时存在时在末尾补 `m`。
- 同步 AGENTS.md、README、CHANGELOG、`src/humanize/time.py` 注释里的计划指向。
- 验收：`pytest tests/test_time.py tests/test_number.py -q` 全绿；手工核对主题文档
  示例表（`2h`、`1h30`/`1h30m`、`45m`、`<1m`、`1h59`、`59m`）；`planctl check` 0 error / 0 warning。

## 结论

- `src/humanize/duration.py` 重写为分钟截断：`total = abs(int(delta.total_seconds()))`，
  `minutes = total // 60`，`<1m` / `{m}m` / `{h}h` / `{h}h{m:02d}` 四分支；
  `unit_suffix=True` 只在小时与分钟段同时存在时补 `m`。移除了 15 分钟网格常量。
- 与计划的偏差：无。计划里的示例与边界全部按预期：`2h`、`1h30`/`1h30m`、`45m`、
  `<1m`、`1h59`、`59m`、负数取绝对值，`m == 0` 时仍是 `2h` 而非 `2h00`。
- 文档同步：AGENTS.md 的 Current plan、README 的 Elapsed time 段、CHANGELOG、
  `src/humanize/time.py` 与 `duration.py` 的注释均指向现行 `docs/plans/compact-delta.md`；
  v1/v2 由 planctl adopt 以 superseded 归档并带 superseded_by / superseded_at。
- 自测：`pytest tests/test_time.py tests/test_number.py -q` 633 passed。
- 未改 `tests/` 下任何文件；未新增公开函数。
