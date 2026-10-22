<!-- align-kit:begin v0.1.0 -->
## Alignment layer (align-kit)

`artifacts/` holds the entry repository: one markdown file per entry (REQ/TASK/PLAN/CON/RAT), YAML frontmatter, schema v0.

- When the user changes a requirement or asks to sync/align artifacts, follow the `aligning-changes` skill in `.agents/skills/aligning-changes/SKILL.md`.
- Run the deterministic CLI before announcing completion: `align index`, `align impact <ID>`, `align detect`, `align verify` (via `uvx align`, or `uv run align` inside the align-kit checkout).
- Fix or explicitly resolve with the user every CRITICAL/HIGH detect finding before completion. Evidence before declaration: paste the `align verify` summary.
<!-- align-kit:end -->
