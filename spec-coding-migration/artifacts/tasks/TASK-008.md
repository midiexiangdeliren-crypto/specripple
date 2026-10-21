---
id: TASK-008
type: task
title: 落基线哈希清单与复算脚本，改写归档完整性口径
status: done
depends_on: []
links: []
---

## Description

新建 `align-kit/docs/archive/pre-skill-product/CHECKSUMS.sha256`（四份正文的完整 sha256 + 注释头），
新建根目录 `check_archive_checksums.py`（逐份比对清单哈希与归档提交 `1dd3103` 的 blob，输出 ASCII，
退出码 0/1/2），并把 `docs/archive/pre-skill-product/README.md` 的完整性声明改写为可复核版本、
显式停用"与原件一致"口径。四份正文本身一个字节都没改（冻结约定）。

Root cause: 归档时只写了"与原件一致"这句自证式声明，没有留下可比对的哈希，也没有把"未修订"钉住。
Expected fix: 任何一份正文被改动、或清单哈希被改坏，复算脚本立即非零退出。
What could break: 脚本依赖 `align-kit` 仍是同一 git 仓且 `1dd3103` 可解析（历史被重写会报 ERROR rc=2
而不是静默通过）；清单文件为新建，尚未提交，由维护者决定入库。
Acceptance that catches it: REQ-006 三条，对应 assertions.yaml 的 command + file_exists + file_contains。

入库前按纪律做两次"必红"自检（只动清单，不动正文，测完逐字节还原）：把某条哈希改一个字符 →
`FAIL: [1] sha256 differs from manifest`，rc=1；把已被修订的 README 以其自身正确哈希追加进清单 →
清单分支通过但 blob 分支报 `FAIL: [5] bytes differ from the archive commit blob`，rc=1；
还原后 `ARCHIVE FROZEN: 4 file(s) match manifest and archive commit`，rc=0。
