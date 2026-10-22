---
kind: task
task: implement-truncate-to-minute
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
# 任务：implement-truncate-to-minute

主题文档：docs/plans/compact-delta.md

## 计划

- 依据：docs/plans/compact-delta.md（v3，当前采纳方案），替换 v2 的 15 分钟网格。
- 改动：`src/humanize/duration.py` 的 `compact_delta` 改为截断到分钟，
  实现 `unit_suffix`（仅 `h` + `m` 两段形式补尾随 `m`），移除 15 分钟网格常量。
- 验收：计划文档示例与边界（2h、1h30/1h30m、45m、<1m、59m、1h59、负数）
  全部一致；tests/test_time.py + tests/test_number.py 通过；planctl check 0/0。

## 结论

- 已按规则 1–8 实现：`abs(int(total_seconds()))` 截断、`// 60` 向下取整、
  `<1m` / `Nm` / `Nh` / `Nh{mm}`，`unit_suffix=True` 只在两段形式追加 `m`。
- 与计划无偏差；未改动 tests/。
