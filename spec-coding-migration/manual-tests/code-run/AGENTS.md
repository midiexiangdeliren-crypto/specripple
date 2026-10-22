<!-- specripple:begin v0.1.0 -->
## Alignment layer (specripple)

`artifacts/` holds the entry repository: one markdown file per entry (REQ/TASK/PLAN/CON/RAT), YAML frontmatter, schema v0.

- When the user changes a requirement or asks to sync/align artifacts, follow the `aligning-changes` skill in `.agents/skills/aligning-changes/SKILL.md`.
- Run the deterministic CLI before announcing completion: `specripple index`, `specripple impact <ID>`, `specripple detect`, `specripple verify` (via `uvx specripple`, or `uv run specripple` inside the specripple checkout).
- Fix or explicitly resolve with the user every CRITICAL/HIGH detect finding before completion. Evidence before declaration: paste the `specripple verify` summary.
<!-- specripple:end -->
