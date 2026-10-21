---
id: TASK-002
type: task
title: 销账已完成项并保留未完成项
status: done
depends_on: []
links: []
---

## Description

docs/plans/product-roadmap.md 近期表把无遥测声明标为已完成并给出出处（README.md 末段），docs/plans/product-development-plan.md
分发卫生小节同步骤改。三平台 CI 与 LICENSE 实测仍缺（无 .github 目录、无 LICENSE 文件），保持待办。

Root cause: 声明类工作先落地、清单后销账，两处文档未同步。
Expected fix: 已完成项不再呈现为待办，未完成项不被顺手销掉。
What could break: 若 README 的无遥测声明行被删除，本项依据失效。
Acceptance that catches it: roadmap.md 与 development-plan.md 的 regex_match 断言。
