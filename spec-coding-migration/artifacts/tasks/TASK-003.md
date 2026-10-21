---
id: TASK-003
type: task
title: 修正两处文档清单中的 README 文件名
status: done
depends_on: []
links: []
---

## Description

align-kit/docs/archive/pre-skill-product/README.md 与 docs/plans/archive/README@2026-10-19.md 都把当前维护文档写成 <!-- planctl:allow 引用归档原文作为证据 -->
"README.md / README.zh-CN.md"，实际仓库自提交 c9d5c5a 起只有单一中文 README.md。两处清单改为
只列实际存在的文件。

Root cause: README 单语化收尾只改了仓库，没回写引用它的两处索引。
Expected fix: 清单与实际文件名一致。
What could break: 若日后重新引入英文 README，需同步恢复该条目。
Acceptance that catches it: 两个文件的 file_not_contains 断言。
