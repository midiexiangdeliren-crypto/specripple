---
id: TASK-005
type: task
title: 在归档索引层标注历史提交计数误差（不改归档原文）
status: done
depends_on: []
links: []
---

## Description

图上不可达但按关键词补入的候选：`align-kit/docs/archive/pre-skill-product/对齐层-开发执行计划.md:79`
写"codex-run 独立 git 仓五个提交留痕"，2026-10-09 用 `git -C manual-tests/codex-run log --oneline`
实测只有 4 个提交（374a061 baseline、2e2243f D11 传播、8bd5580 D11 交互消解、d945732 D13 DSH）。

Root cause: 该句写在 D13 会话收尾时，最后一个提交尚未落或计数按会话数估计，事后无人复核。
Expected fix: 归档正文按"字节级原样、sha256 与原件一致"的约定保持不动，误差只写进同目录
README 的状态表（活索引层），读者从索引即可得知该表述不实。
What could break: 若直接改归档正文，会破坏本目录 README 的字节一致性承诺与后续引用可信度；
若不标注，历史文档继续传播一个假事实。
Acceptance that catches it: 归档目录 README 的状态表含该误差标注与四个提交号；本轮无机器断言
覆盖（该目录非 git 仓外可控范围、且属说明性文字），结论靠人工复核 + 上面那条 git log 复跑。
