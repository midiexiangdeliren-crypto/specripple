---
kind: topic
topic: gate-scan-scope
status: active
version: 4
updated: 2026-11-17
targets: [planctl/planctl.py, planctl/tests/test_planctl.py, .planctlignore]
merged_from: [T-2026-10-30-scan-scope]
---
# gate-scan-scope

## 现行结论

E6/E7/E8 的引用扫描只读"活文件"：

- 隐藏目录不算活文件（`.git`、`.venv`、`.pytest-tmp*`、`.workbuddy` 都是本地状态）；
- 项目根 `.planctlignore` 声明的路径不算活文件。每行一个根相对路径，前缀匹配，
  `#` 注释，空行忽略；它只影响引用扫描与项目发现，不影响 `docs/plans` / `docs/specs`
  的加载——权威文档不能被"忽略"掉；
- 未治理的根做项目发现时同样不进入被忽略的目录。

被忽略的树是实验基质、历史快照和测试夹具：它们内部的本仓库无关引用不是活引用。
`install-hooks` 的激活提示改用 `docs/plans/<topic>.md` 占位，避免自己成为一条悬空引用。

## 变更记录

- 2026-10-30 v1：建立主题文档。
- 2026-10-30 v2：引用扫描与项目发现尊重 .planctlignore 与隐藏目录；check l2 由数百条 E7 降为 0/0；SPEC-301 冻结（来自任务 T-2026-10-30-scan-scope）
- 2026-11-11 v3：复核 W2 漂移——`planctl.py` 与 `test_planctl.py` 在 11-03 因条目级 Git 基线改动；扫描范围只读活文件的规则未变，结论仍成立
- 2026-11-17 v4：复核 W2 漂移——`planctl.py` 在 11-17 因“每条 accept 独占 basetemp”（e1f8e6e）改动，此后每条 accept 会在根目录留下形如 `.pytest-tmp-planctl-<pid>-<纳秒>` 的目录。它们仍以 `.pytest-tmp` 开头、仍是隐藏目录，按本主题的两条规则都不算活文件，扫描范围无需扩写；被 kill 的运行会留下这种目录，属于本地状态，已手工清掉四个

