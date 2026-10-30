# scan-scope

计划层的引用扫描（E6/E7/E8）只读活文件：这是它在带夹具/实验基质的真实仓库里能启用的前提。

背景：2026-10-30 `docs/plans/` 首次进入仓库根。此前没有计划文档时 `check` 走 E0 提前返回，
引用扫描从未运行。首次 `check --level l2` 产出数百条 E7，全部来自非活文件——`experiment3/`
等实验基质、`spec-coding-migration/` 历史快照、`planctl/tests/` 与 `planctl/demo/` 夹具、
被 `.gitignore` 忽略的 `.pytest-tmp*`、本地状态 `.workbuddy/`，以及产品文档里的示意路径。
把试验数据和测试夹具当成"活引用"，等于要求门禁对不是它的输入负责。

## SPEC-301 引用扫描与项目发现只覆盖活文件

```spec
id: SPEC-301
status: active
owner: human
budget: 300
scope:
  - planctl/planctl.py#iter_text_files
  - planctl/planctl.py#discover_projects
  - planctl/planctl.py#load_scan_ignore
  - planctl/planctl.py#_scan_ignored
  - planctl/planctl.py#cmd_install_hooks
  - planctl/planctl.py#HYGIENE_FILES
  - planctl/tests/test_planctl.py#test_planctlignore_keeps_fixture_trees_out_of_the_reference_scan
  - planctl/tests/test_planctl.py#test_hidden_directories_are_not_scanned
  - planctl/tests/test_planctl.py#test_discover_projects_honours_planctlignore
  - .planctlignore
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-301 planctl/tests/test_planctl.py -k "planctlignore or hidden_directories"
    expect: rc0
```

规则：相对根路径的任一父级以 `.` 开头时，该文件不算活文件；项目根 `.planctlignore`
声明的路径前缀同样不算。`.planctlignore` 每行一个根相对路径，`#` 注释、空行忽略，
只影响引用扫描与 `discover_projects`，不影响 `docs/plans` / `docs/specs` 的加载——
权威文档不能被"忽略"掉。`discover_projects` 在未治理的根下也不进入被忽略目录。

`install-hooks` 的激活提示原来指向一个示例计划文件，现在改用 `docs/plans/<topic>.md`
占位：提示语本身不应成为一条悬空引用（它会在任何启用了计划层的仓库里被 E7 读到）。

`HYGIENE_FILES` 增补 `.planctlignore`，判据与 `.gitignore` 相同：配置改变工具行为，
不改变程序行为，不属于代码改动。
