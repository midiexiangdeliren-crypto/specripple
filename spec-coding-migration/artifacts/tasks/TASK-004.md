---
id: TASK-004
type: task
title: 为本目录建立最小验收配置
status: done
depends_on: []
links: []
---

## Description

`Desktop\spec coding` 此前无 artifacts/、无 assertions.yaml、非 git 仓，文档一致性没有机器门禁。
本任务按技能的路径 C 建立最小条目集（REQ-001..004、随核对补入的各 TASK、CON-001、RAT-001）与 assertions.yaml：
已完成事实进 pass_to_pass（含跑真实检查的 command 断言组），本轮待改的文档表述进 fail_to_pass。

Root cause: 该目录只做文档与实测留痕，从未接入对齐层。
Expected fix: index 与 detect 零 finding，verify 能红绿分阶段反映文档修正状态。
What could break: 本目录不是 git 仓，没有变更基线，删除或削弱断言不会被机器发现，只能靠 CON-001
第 3 条纪律与人工复核。
Acceptance that catches it: REQ-004 的三条验收对应 assertions.yaml 的 command 断言组。
