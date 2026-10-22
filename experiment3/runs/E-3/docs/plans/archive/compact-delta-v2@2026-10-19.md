---
kind: topic
topic: compact-delta
status: superseded
version: 2
updated: 2026-08-03
targets: [src/humanize/duration.py]
superseded_by: docs/plans/compact-delta.md
superseded_at: 2026-10-19
---
# compact_delta v2：15 分钟网格

> **已作废**：本方案已被 `docs/plans/compact-delta.md`（v3，截断到分钟）取代，
> 仅作历史记录，不得作为开发依据。

- 日期：2026-08-03
- 作者：@wang
- 状态：已作废（superseded by v3）

## v1 的问题

线上反馈：整小时取整把 55 分钟报成 `1h`，把 89 分钟报成 `2h`，
排障时误以为任务跑了两小时。误差接近 100%。

## 方案

改成 15 分钟网格：先按 15 分钟四舍五入，再格式化。

| 输入 | 输出 |
| --- | --- |
| 30 秒 | `0m` |
| 45 分钟 | `45m` |
| 90 分钟 | `1.5h` |
| 2 小时 | `2h` |

小数形式统一保留一位有效小数（`1.5h`、`2.5h`、`0.25h` 不会出现，因为网格是 15 分钟）。

## 已知问题

- 中文语境下 `1.5h` 不自然，产品侧提过两次。
- 网格导致 44 分钟和 46 分钟输出相同，仍然丢精度。
- `unit_suffix` 尚未实现，只占位。

## 决策

- 2026-08-03 评审通过，先修 v1 的严重误差。
- @wang 提出下一步做精确到分钟，留待 9 月评审。
