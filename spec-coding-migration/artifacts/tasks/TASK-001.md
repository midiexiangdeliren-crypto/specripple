---
id: TASK-001
type: task
title: 改写 CHANGELOG 与三处取包指引的发版表述
status: done
depends_on: []
links: []
---

## Description

按 RAT-001 裁决改写表述，不动仓库真值：CHANGELOG.md 的 v0.2.0 段去掉不存在的 "git tag v0.2.0"，
以提交号 1dd3103 表述检查点；README.md、docs/migration.md、docs/architecture.md 的取包路径删除
"从 GitHub release 下载/取 zip"，只保留 build-skill 自构建与 git 直装；docs/plans/product-development-plan.md
统一 v0.2.0 检查点的推送口径为已推送至 main。

Root cause: 发版收尾（打标签、建 release）滞后于文档撰写，文档按"即将发布"的假设写死了产物名。
Expected fix: 上述四处表述与实测真值一致。
What could break: 若维护者随后补打标签并发布 release，本轮改写需回滚为指向 release 的指引。
Acceptance that catches it: assertions.yaml 中 fail_to_pass 的四条 file_not_contains 与一条 regex_match。
