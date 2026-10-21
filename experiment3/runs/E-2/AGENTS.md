# AGENTS.md

## Repo conventions

- Python 3.9+. Run tests with `pytest`, lint with `ruff`.
- Public API is re-exported from `src/humanize/__init__.py`.
- Do not add a public function without adding it to README and `__all__`.

## 计划文档纪律（planctl）

- 开工前先读 docs/plans/<topic>.md；archive 里的文档不是开发依据。
- 改动挂在任务计划下；结束用 close 收口。
- 提交前 planctl check 必须 rc=0。

## Current work

- Current plan: docs/plans/compact-delta.md（v1/v2 在 docs/plans/archive/，仅作历史参考）
- Elapsed-time formatting lives in `src/humanize/duration.py`.
