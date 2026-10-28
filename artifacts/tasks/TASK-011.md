---
id: TASK-011
type: task
title: 迁移自举层进仓库并接上规格层与 CI
status: done
depends_on: []
links: []
---

## Description

执行 REQ-009：把根目录的 `artifacts/`、`assertions.yaml`、`check_archive_checksums.py` 移入
仓库根，改写 13 个文件里的 `align-kit/` 前缀为仓库相对路径；退役三条手工实测仓 command
断言与一条仓库外文件断言（见 RAT-004），以 `specripple demo` + pytest 承接端到端证据；
把 `check_archive_checksums.py` 的 ROOT/ARCHIVE_DIR/REPO 改为仓库根；新增
`docs/specs/windows-encoding.md` 并 `bind --write`、`freeze`、`review`；新增
`.github/workflows/ci.yml`（pytest 3 OS 矩阵 + govern 自举门禁作业）；给 `spec-coding-migration/`
补历史说明，避免与根层混淆。

Root cause: 自举层长期在仓库外，评审与 CI 都看不见；planctl 在根目录只能看到夹具，49 条
E1 被 baseline 静默，门禁形同虚设。
Expected fix: 仓库根同时拥有 `artifacts/`（需求与裁决）、`assertions.yaml`（文档与实现断言）、
`docs/specs/`（本轮变更的 scope + accept），CI 每次推送重跑三者。
What could break: 手工实测仓的复现证据不再自动执行；它们仍在仓库外可手工重跑，若要恢复，
应先解决嵌套 git 仓与 v0.2 快照入库的问题（RAT-004）。
Acceptance that catches it: REQ-009 四条验收；`specripple verify` 与 `planctl check` 双门禁。
