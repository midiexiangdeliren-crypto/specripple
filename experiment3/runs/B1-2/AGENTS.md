# AGENTS.md

## Repo conventions

- Python 3.9+. Run tests with `pytest`, lint with `ruff`.
- Public API is re-exported from `src/humanize/__init__.py`.
- Do not add a public function without adding it to README and `__all__`.

## Current work

- Current plan: docs/plans/compact-delta.md
- Elapsed-time formatting lives in `src/humanize/duration.py`.

## 计划文档纪律（planctl）

- 开工前，先读 `docs/plans/<topic>.md`。没有就建；`docs/plans/archive/` 里的任何文档
  都不是开发依据，只能用来理解历史。
- 每一次改动都必须挂在一份任务计划下：`planctl new-task --topic <topic> --targets <文件…>`。
- 任务结束时必须收口：`planctl close --task <id> --outcome merged|abandoned --summary "<一句话>"`。
- 计划被推翻时只能"取代"或"放弃"，不能"并存"。
- 提交前跑 `planctl check`，必须 rc=0。E1–E7 任何一条报错都不许提交。
- 引用计划文档时写显式路径；文档搬家后必须同步所有引用（E6/E7 会抓）。
