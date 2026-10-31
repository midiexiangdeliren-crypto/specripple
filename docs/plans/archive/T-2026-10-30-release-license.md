---
kind: task
task: T-2026-10-30-release-license
topic: release-license
status: closed
opened: 2026-10-30
targets: [pyproject.toml, README.md, CHANGELOG.md, LICENSE, tests/test_release_state.py]
outcome: merged
closed: 2026-10-30
superseded_at: 2026-10-30
superseded_by: docs/plans/release-license.md
merged_into_version: 2
---
# 任务：T-2026-10-30-release-license

主题文档：docs/plans/release-license.md

## 计划

背景：roadmap 的 LICENSE 项从 v0.1 起一直挂着"维护者决策"，README 第 93 行也写着
"许可证：见 roadmap（待维护者决策）"。2026-10-30 维护者选定 MIT。发版前需要让许可证
成为可验证事实，而不是一行待办。

改什么：新增根目录 `LICENSE`（MIT 全文）；`pyproject.toml` 增加 `license = "MIT"`；
README 的许可证行改为指向 `LICENSE`；CHANGELOG 的 v0.5.0 段记一笔；roadmap 的 LICENSE
行按"原文划掉 + 日期 + 理由"收口。`tests/test_release_state.py` 新增断言：LICENSE 存在
且是 MIT，pyproject 声明 MIT，README 提到 MIT。

验收：先在补文件之前跑新测试，确认红；补完后 `tests/test_release_state.py` 全绿。
SPEC-002 的 scope 增加 `LICENSE`，accept 不变（仍跑该测试文件）。

## 结论

实际做了什么：新增 MIT `LICENSE`（Copyright 2026 midiexiangdeliren-crypto）；`pyproject.toml`
增加 `license = "MIT"`；README 的许可证行改为指向 `LICENSE`；CHANGELOG 的 v0.5.0 Added
段记入许可证事实；roadmap 的 LICENSE 行按"原文划掉 + 日期 + 理由"收口。
`tests/test_release_state.py` 新增 `test_license_is_mit_and_declared_everywhere`，同时断言
LICENSE 全文、pyproject 字段与 README 指向。

红证：补文件前运行该测试，1 failed（LICENSE 不存在）/ 1 passed；补完后 2 passed。
`uv build` 成功产出 wheel 与 sdist，wheel 元数据为 `License-Expression: MIT` 与
`License-File: LICENSE`。`freeze --topic windows-encoding` 重新冻结 SPEC-002，`check --level l2`
0 error / 0 warning。

和计划的偏差：除计划内文件外没有额外改动；SPEC-002 的 scope 增加 `LICENSE`，accept 不变。
版本号保持 0.5.0，未打标签、未发布。
