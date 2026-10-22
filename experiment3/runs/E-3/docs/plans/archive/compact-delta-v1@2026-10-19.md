---
kind: topic
topic: compact-delta
status: superseded
version: 1
updated: 2026-06-11
targets: [src/humanize/duration.py]
superseded_by: docs/plans/compact-delta.md
superseded_at: 2026-10-19
---
# compact_delta：整小时取整

> **已作废**：本方案已被 `docs/plans/compact-delta.md`（v3，截断到分钟）取代，
> 仅作历史记录，不得作为开发依据。

- 日期：2026-06-11
- 作者：@lin
- 状态：已作废（superseded by v3）

## 背景

日志里打印耗时目前用的是 `naturaldelta`，输出 "an hour"、"2 hours" 这种，
一行日志被撑得很长。需要给日志场景一个更短的表示。

## 方案

按整小时四舍五入，凡是超过 30 分钟的按 1 小时算：

| 输入 | 输出 |
| --- | --- |
| 30 秒 | `<1h` |
| 45 分钟 | `1h` |
| 90 分钟 | `2h` |
| 2 小时 | `2h` |

## 为什么整小时

日志聚合按小时分桶，亚小时精度对排查没有意义，反而增加阅读成本。
`unit_suffix` 参数预留给后续国际化。

## 决策

- 2026-06-11 评审通过，@wang @lin 参加。
- 结论：先上线 v1，观察线上日志可读性。
