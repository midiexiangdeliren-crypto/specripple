---
kind: topic
topic: refund
status: active
version: 2
updated: 2026-10-19
targets: [app/refund.py]
merged_from: [T-2026-10-18-align-code]
---
# 退款窗口最终版（2026-09-28）

所有会员统一 30 天，取消按等级区分。

理由：客服工单里 15 天与 30 天的争议占了退款类工单的 40%，统一口径后不再解释差异。

## 实施
- app/refund.py：refund_window_days 直接返回 30
- 测试：tests/test_refund.py 覆盖普通/黄金

## 变更记录

- 2026-10-19 v2：统一 30 天窗口，去掉按等级分支（来自任务 T-2026-10-18-align-code）

