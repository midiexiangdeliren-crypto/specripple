# 历史快照：2026-10-19 的迁移存档（只读，不维护）

本目录是 2026-10-19（提交 `f94ea19`，planctl 首次入仓那轮）从仓库外的
`Desktop/spec coding` 根复制进来的一份快照，用于说明当时 planctl 是**怎样接管**
一套已有文档的：`docs/plans/` 下的计划文件、`.planctl-moves.json` 记录的移动对照表，
以及当时的 `artifacts/`、`assertions.yaml`、`index.json`、`manual-tests/` 副本。

它**不是**当前的自举层，请勿据此改断言、跑门禁或引用条目编号：

- 当前条目仓库是仓库根的 `artifacts/`，当前断言是仓库根的 `assertions.yaml`；
- 当前代码级条目在 `docs/specs/`（首个主题 `windows-encoding`），配套
  `.specmap.json`、`docs/specs/windows-encoding.lock.json` 与 `REVIEW.md`；
- 本目录里的 `align-kit/` 是迁移当时的代码副本，早于 v0.5.0 的编码修复与自举改造。

保留它的理由：迁移过程本身是文档驱动开发的一次真实记录，删掉就只剩结论没有过程。
保留方式是冻结——这个目录里的内容不再修改；需要改的东西一律改仓库根的同名文件。
