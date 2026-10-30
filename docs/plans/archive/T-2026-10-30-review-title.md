---
kind: task
task: T-2026-10-30-review-title
topic: review-title
status: closed
opened: 2026-10-30
targets: [planctl/planctl.py, planctl/tests/test_evidence.py]
outcome: merged
closed: 2026-10-30
superseded_at: 2026-10-30
superseded_by: docs/plans/review-title.md
merged_into_version: 2
---
# 任务：T-2026-10-30-review-title

主题文档：docs/plans/review-title.md

## 计划

背景：2026-10-30 用 `planctl review` 重生成证据时，本地目录叫 `align-kit`，REVIEW 标题
变成 `# REVIEW — align-kit`；CI 检出目录叫 `specripple`，标题是 `# REVIEW — specripple`。
同一份提交、同一套断言，只因检出路径不同就产出不同的证据头，违反"报告可 diff"。

改什么：新增 `project_title(root)`，按行解析 `pyproject.toml` 的 `[project]` 段取 `name`，
解析不到回退 `root.name`；`cmd_review` 的默认标题改用它，`--title` 语义不变。

验收：三个测试——pyproject 名与目录名不同时取 pyproject；无 pyproject 时回退目录名；
显式 `--title` 覆盖两者。规格条目 `docs/specs/review-title.md` 的 accept 跑
`test_evidence.py -k review_title`。偏差预期：不改 `tools/planctl.py` 的生成方式，
仍由 `install-hooks` 镜像，E11 按既有镜像继承规则放行。

## 结论

实际做了什么：`project_title(root)` 读取 `pyproject.toml` 的 `[project].name`，读不到时回退
`root.name`；`cmd_review` 的默认标题改用它，显式 `--title` 仍优先。`test_evidence.py` 新增
三条用例：默认取 pyproject、无 pyproject 回退目录名、`--title` 覆盖。红证：在修复前的 HEAD
上运行同一测试文件，`test_review_title_defaults_to_pyproject_name` 失败，1 failed / 2 passed；
修复后 3 passed。`bind` 后 `freeze --topic review-title` 冻结，SPEC-201 在 REVIEW 中 PASS。

和计划的偏差：无行为偏差。额外发现 `bind` 重写 `.specmap.json` 会被变更层判 E11，
不在本任务范围内，另开 `gate-generated-outputs` 主题处理。
