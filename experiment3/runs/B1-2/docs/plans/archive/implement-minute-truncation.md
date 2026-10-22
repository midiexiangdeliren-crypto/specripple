---
kind: task
task: implement-minute-truncation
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
# 任务：implement-minute-truncation

主题文档：docs/plans/compact-delta.md

## 计划

按 docs/plans/compact-delta.md v3 重写 `compact_delta`：

- 去掉 15 分钟网格与小时小数形态，改为对 `abs(int(delta.total_seconds()))`
  截断到分钟。
- `<1m` / `{m}m` / `{h}h` / `{h}h{m:02d}` 四种形态。
- `unit_suffix=True` 仅在同时有小时与分钟时补尾部 `m`。
- 验收：文档示例与边界（119:59 → `1h59`、59:59 → `59m`）全部对上；
  `pytest tests/test_time.py tests/test_number.py -q` 通过。

## 结论

按 docs/plans/compact-delta.md v3 重写 `src/humanize/duration.py::compact_delta`：
删去 15 分钟网格与 `1.5h` 小数形态，改为对秒数截断后取整分钟，输出
`<1m` / `{m}m` / `{h}h` / `{h}h{m:02d}`；`unit_suffix=True` 仅在小时与分钟
同时存在时补尾部 `m`。未偏离计划，未改动 tests/。
