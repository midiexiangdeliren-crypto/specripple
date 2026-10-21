---
kind: task
task: T-2026-10-18-align-code
topic: refund
status: closed
opened: 2026-10-19
targets: [app/refund.py]
outcome: merged
closed: 2026-10-19
superseded_at: 2026-10-19
superseded_by: docs/plans/refund.md
merged_into_version: 2
---
# 任务：T-2026-10-18-align-code

主题文档：docs/plans/refund.md

## 计划

把 app/refund.py 与主题文档对齐：统一 30 天，去掉按等级分支。

## 结论

refund_window_days 改为无条件返回 30，删除 tier 分支；与主题文档一致。
