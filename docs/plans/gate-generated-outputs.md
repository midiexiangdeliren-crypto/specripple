---
kind: topic
topic: gate-generated-outputs
status: active
version: 4
updated: 2026-11-17
targets: [planctl/planctl.py, planctl/tests/test_change.py]
merged_from: [T-2026-10-30-specmap-output]
---
# gate-generated-outputs

## 现行结论

`bind` 是门禁命令，`bind --write` 写出的 `.specmap.json` 是门禁自己的产物，和 `review`
写出的 `REVIEW.md`、`delta` 写出的 `SPEC-DELTA.md` 同类：变更集不把它算作代码改动，
E11/E15/E18 不对它开口。判定按仓库根下的那个文件名精确匹配，嵌套目录里的同名文件仍按
普通文件处理——planctl 只维护根目录的这一份绑定索引。

这样"新增条目 → bind → check --level l2"的合法顺序不会因为生成物被判越界。改动只影响
变更层对路径的分类，不动绑定内容、冻结摘要与符号解析。

## 变更记录

- 2026-10-30 v1：建立主题文档。
- 2026-10-30 v2：根 .specmap.json 不再算代码；回归用例红证通过；SPEC-102 范围扩写并重冻结（来自任务 T-2026-10-30-specmap-output）
- 2026-11-11 v3：复核 W2 漂移——`planctl.py` 与 `test_change.py` 在 11-03 因 P5/P5.3 与 `.tex` 归散文改动；生成物按仓库根文件名精确匹配的规则未变，结论仍成立
- 2026-11-17 v4：复核 W2 漂移——`planctl.py` 在 11-17 因“每条 accept 独占 basetemp”（e1f8e6e）改动；变更层对生成物的分类不读 accept 执行状态，结论仍成立

