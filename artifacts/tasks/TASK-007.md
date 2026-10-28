---
id: TASK-007
type: task
title: 把分发副本门禁缺口登记进两份计划文档
status: deprecated
depends_on: []
links: []
---

## Description

只在本机加了外部核对脚本不算闭环——别人检出仓库时看不到这个坑。本次把缺口写进
`docs/development-plan.md` 第 2 节"分发卫生"（新增"分发副本一致性门禁"一条，
含快照机制、`dist/` 被 `.gitignore` 排除、2026-10-09 实测命中一次、修法方向与可参考脚本），
以及 `docs/roadmap.md` 近期表（新增"分发副本一致性"一行，判据"副本与源文件不一致即失败"）。

Root cause: 分发产物不在版本控制与断言覆盖范围内，缺一条构建后一致性检查。
Expected fix: 后续以仓库测试或 CI 步骤实现该检查；本轮只登记，不改 `src/`、不改测试。
What could break: 若长期停留在登记状态，下一次改文档仍可能重演"仓库绿、分发包仍旧"。
Acceptance that catches it: REQ-005 的三条验收，对应 assertions.yaml 中两条 file_contains 断言。

> **退役（2026-10-28）**：本任务登记的两条计划项（"分发副本一致性门禁"、"分发副本一致性"）
> 随分发链条一起撤回，`assertions.yaml` 中对应的两条 `file_contains` 断言同日删除；
> 原文中的 "What could break" 不再成立——没有分发包，也就没有"仓库绿、分发包仍旧"这一层。
> 裁决见 RAT-002。
