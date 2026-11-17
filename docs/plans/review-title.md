---
kind: topic
topic: review-title
status: active
version: 4
updated: 2026-11-17
targets: [planctl/planctl.py, planctl/tests/test_evidence.py]
merged_from: [T-2026-10-30-review-title]
---
# review-title

## 现行结论

`planctl review` 写出的 `REVIEW.md` 标题默认取项目名：根目录 `pyproject.toml` 的
`[project].name`；没有该字段（或没有 pyproject）时回退到检出目录名。显式 `--title`
仍然优先。标题必须与检出目录名无关，否则同一份代码在本地（`align-kit`）与 CI
（`specripple`）会生成标题不同、无法逐行 diff 的证据文件。

## 变更记录

- 2026-10-30 v1：建立主题文档。
- 2026-10-30 v2：REVIEW 默认标题改取 pyproject 项目名；三条用例与红证；SPEC-201 已冻结并通过（来自任务 T-2026-10-30-review-title）
- 2026-11-11 v3：复核 W2 漂移——`planctl.py` 与 `test_evidence.py` 在 11-03 因 accepted 证据门改动；标题的 pyproject 回退链未变，结论仍成立
- 2026-11-17 v4：复核 W2 漂移——`planctl.py` 在 11-17 因“每条 accept 独占 basetemp”（e1f8e6e）改动；标题取自 `[project].name` 的回退链不读 accept 结果，结论仍成立

