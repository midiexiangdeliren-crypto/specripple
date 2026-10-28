---
id: TASK-006
type: task
title: 重建技能包并机器核对分发副本与仓库 README 一致
status: deprecated
depends_on: []
links: []
---

## Description

README 的取包表述改对后，`dist/` 里 09-20 构建的技能包仍是旧快照：实测
`dist/specripple-skill-v0.2.0.zip` 成员 `specripple/runtime/README.md` 中
`'GitHub release' in text` 为 True，展开目录 `dist/specripple/runtime/README.md` 同样旧。
装了包的宿主在技能 runtime 里读到的仍是被删掉的那条路径——仓库全绿也挡不住这一层。

做法：`specripple build-skill --out dist --force` 重建（built 54 files, v0.2.0），
zip sha256 前缀 4b2bcfea05227301 → 5e525e55b46381a8，新副本 `'GitHub release'` 为 False；
用新包自带入口跑真实项目回归 `scripts/run.py verify --root manual-tests/skill-run/proj`
→ `verify: PASS (7 assertions)` rc=0，证明 runtime 完整可用。
再把核对固化成 `check_dist_pkg_readme.py`（比对仓库 README 与展开目录、zip 内成员三处字节，
并检查仓库 README 自身不再含旧表述），作为 fail_to_pass 的一条 command 断言入库。
入库前按纪律做了两次"改坏输入必红"自检：把展开目录与 zip 都换成旧文案 → exit 1；
只换 zip → exit 1 且指名成员路径。

Root cause: 分发产物是构建时快照，`dist/` 又被 .gitignore 排除，仓库断言只覆盖源文件时
副本刷新不在任何门禁里。
Expected fix: 任何 README 文案改动后不重建包就会红灯，而不是静默发出旧说明。
What could break: 该断言依赖 `dist/` 存在；换机器或清理 dist 后需先跑一次 build-skill 才能绿。
Acceptance that catches it: REQ-001 第 5 条验收。

> **退役（2026-10-28）**：`build-skill` 与 `dist/` 技能包在 v0.3 移除后，本任务重建的
> 产物与 `check_dist_pkg_readme.py` 核对脚本都不再是仓库的一部分；记录保留为历史，
> 其结论（分发产物是构建时快照，必须机器核对）不再适用于当前纯 CLI 发版形态。
> 裁决见 RAT-002。
