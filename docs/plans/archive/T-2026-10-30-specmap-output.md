---
kind: task
task: T-2026-10-30-specmap-output
topic: gate-generated-outputs
status: closed
opened: 2026-10-30
targets: [planctl/planctl.py, planctl/tests/test_change.py]
outcome: merged
closed: 2026-10-30
superseded_at: 2026-10-30
superseded_by: docs/plans/gate-generated-outputs.md
merged_into_version: 2
---
# 任务：T-2026-10-30-specmap-output

主题文档：docs/plans/gate-generated-outputs.md

## 计划

背景：2026-10-30 实跑 review-title 增量时，按流程新增条目后执行 `bind --write`，
紧接着 `planctl review` 的变更层报 `[ERROR E11] .specmap.json 不在任何 active
条目的 scope 内`。`docs/architecture.md` 已把 `.specmap.json` 列为 `bind` 的产物，
`SPEC-102` 也已规定 `REVIEW.md`/`SPEC-DELTA.md` 这类生成物不算代码改动——绑定文件是同一类，
只是当初漏了。

改什么：`is_code_path` 在仓库根精确匹配 `.specmap.json` 并返回 False；嵌套目录里的同名
文件不受影响。同步 `tools/planctl.py` 镜像（E11 的 mirror 继承允许）。

为什么：否则"先 bind 再 check"这一合法顺序永远红，直到提交；而门禁对自己的产物报警，
正是 SPEC-102 第 1 条要消灭的情况。

验收：`test_change.py` 新增 `test_generated_spec_map_is_never_code`——提交后仅重写
`.specmap.json`，`check_change_set` 的 `code_changes()` 为空且无 findings。先证明它在
未修复代码上会红，再改实现。

预期偏差：无。

## 结论

实际做了什么：`is_code_path` 对仓库根的 `.specmap.json` 返回 False，嵌套同名文件不受影响；
`test_change.py` 新增 `test_generated_spec_map_is_never_code`。红证：修复前该用例失败于
`['.specmap.json'] != []`，修复后通过；`test_change.py` 全 37 条通过。SPEC-102 的 scope
补 `planctl/planctl.py#is_code_path` 并把同类漏项写进正文，`freeze --topic gate-portability`
重新冻结，两个条目的 accept 均 PASS。

和计划的偏差：无。`tools/planctl.py` 由 `planctl/planctl.py` 字节复制同步，E11 按镜像继承放行。
