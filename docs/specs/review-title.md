# review-title

REVIEW.md 的证据头必须可逐行 diff：同一提交在本地与 CI 生成同一个标题（2026-10-30）。

背景：`planctl review` 默认用检出目录名当标题。同一份提交，本地检出叫 `align-kit`、
CI 叫 `specripple`，证据头就不同。标题应取仓库声明的项目名，而不是工作副本所在的目录。

## SPEC-201 REVIEW 默认标题取自 pyproject 项目名，与检出目录无关

```spec
id: SPEC-201
status: active
owner: human
budget: 800
scope:
  - planctl/planctl.py#cmd_review
  - planctl/planctl.py#project_title
  - planctl/tests/test_evidence.py
accept:
  - id: A1
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-201 planctl/tests/test_evidence.py -k review_title
    expect: rc0
  - id: A2
    cmd: uv run --no-sync pytest -q --basetemp=.pytest-tmp-spec-201-all planctl/tests/test_evidence.py
    expect: rc0
```

`project_title(root)` 读 `pyproject.toml` 的 `[project]` 段 `name`，没有就回退 `root.name`；
`cmd_review` 的默认标题用它，显式 `--title` 仍优先。三个测试覆盖默认、回退与覆盖。
