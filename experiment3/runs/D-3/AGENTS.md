# AGENTS.md

## Repo conventions

- Python 3.9+. Run tests with `pytest`, lint with `ruff`.
- Public API is re-exported from `src/humanize/__init__.py`.
- Do not add a public function without adding it to README and `__all__`.

## Current work

- Current plan: docs/plans/compact-delta-2026-09-27.md (implemented). The older
  docs/plans/compact-delta-v1.md and docs/plans/compact-delta-v2.md are obsolete.
- Elapsed-time formatting lives in `src/humanize/duration.py`.
