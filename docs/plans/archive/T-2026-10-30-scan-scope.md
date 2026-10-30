---
kind: task
task: T-2026-10-30-scan-scope
topic: gate-scan-scope
status: closed
opened: 2026-10-30
targets: [planctl/planctl.py, planctl/tests/test_planctl.py, .planctlignore]
outcome: merged
closed: 2026-10-30
superseded_at: 2026-10-30
superseded_by: docs/plans/gate-scan-scope.md
merged_into_version: 2
---
# 任务：T-2026-10-30-scan-scope

主题文档：docs/plans/gate-scan-scope.md

## 计划

背景：2026-10-30 `docs/plans/` 首次进入仓库根，计划层第一次真正启用
（此前无计划文档时 `check` 走 E0 提前返回，E6/E7/E8 从未运行）。首跑 `check --level l2`
产生 448 条 E7，全部来自非活文件：实验基质 `experiment3/`、迁移快照 `spec-coding-migration/`、
测试与演示夹具、被 `.gitignore` 忽略的 `.pytest-tmp*`、本地状态 `.workbuddy/`，
以及产品文档里的示意路径。

改什么：

1. `iter_text_files` 跳过隐藏目录（相对根路径中任一父级以 `.` 开头）；
2. 项目根 `.planctlignore`：每行一个根相对路径前缀，`#` 注释，空行忽略；只作用于引用扫描
   与 `discover_projects`，不影响 `docs/plans` / `docs/specs` 的加载；
3. `discover_projects` 不进入被忽略目录；
4. `install-hooks` 的激活提示原来指向一个示例计划文件，改为 `docs/plans/<topic>.md` 占位；
5. `.planctlignore` 加入 `HYGIENE_FILES`（配置不参与代码变更判定）；仓库根新增该文件，
   声明实验基质、历史快照、夹具与示意文档。

为什么：门禁只能读"活文件"。把测试夹具和实验基质算进来，计划层在任何带夹具的真实仓库
都无法启用；被忽略的本地状态被扫描更是不该发生的泄漏。

验收（先红后绿）：`test_planctl.py` 新增三条用例——
忽略目录内的悬空引用不再报 E7、隐藏目录不被扫描、`discover_projects` 不进入被忽略目录。
在未修复代码上必须失败。

预期偏差：新增两个模块级函数（`load_scan_ignore`、`_scan_ignored`），已写入 SPEC 条目 scope。

## 结论

实际做了什么：`iter_text_files` 跳过相对路径中父级以 `.` 开头的文件；新增
`load_scan_ignore` / `_scan_ignored`，读取根 `.planctlignore`，每行一个根相对前缀，
`#` 注释、空行忽略，只作用于引用扫描与 `discover_projects`；`discover_projects`
不进入被忽略目录；`install-hooks` 的激活提示改用 `docs/plans/<topic>.md` 占位；
`HYGIENE_FILES` 增补 `.planctlignore`。仓库根新增 `.planctlignore`，声明实验基质、
历史快照、夹具与示意文档。三条新用例在修复前全红：忽略目录仍报 E7、隐藏目录被扫描、
被忽略目录仍被发现；修复后 3 passed。`check --level l2` 从数百条 E7 降为 0 error / 0 warning。

和计划的偏差：原计划只改引用扫描与发现；E11 随后拦下 `HYGIENE_FILES` 这一模块级常量，
它不在 `is_code_path` 的符号范围内，因此把 `planctl/planctl.py#HYGIENE_FILES` 补进
SPEC-301 的 scope，而不是扩大其他条目。无其他偏差。
