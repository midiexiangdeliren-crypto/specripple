<!-- specripple:begin v0.1.1 -->
## Alignment layer (specripple)

`artifacts/` holds the entry repository: one markdown file per entry (REQ/TASK/PLAN/CON/RAT), YAML frontmatter, schema v0.

- When the user changes a requirement or behavior, or asks to sync/align artifacts, code, or tests, follow the `specripple` skill at `.agents/skills/specripple/SKILL.md`. It is the single entry: project onboarding, the alignment workflow, conflict checks and resolution, and the artifact/assertion formats.
- Run the deterministic CLI through the skill's tool entry before announcing completion (see install notes below for how to invoke it).
- Baseline detection stays in report mode so pre-existing findings stay visible. Gate completion on `specripple detect --root . --fail-on HIGH` exiting 0: a nonzero exit means CRITICAL/HIGH findings remain and completion must not be declared. Fix or explicitly resolve every CRITICAL/HIGH finding with the user. Evidence before declaration: paste the `specripple verify` summary and report every supplementary candidate as modified, checked (with reason), or unconfirmed.
- Skills are discovered by the host when supported; when in doubt, read and follow `.agents/skills/specripple/SKILL.md` explicitly instead of assuming it was auto-loaded.

Install / invoke the CLI (specripple is distributed via GitHub, not PyPI):

- No install: `uvx --from git+https://github.com/midiexiangdeliren-crypto/specripple specripple <command>`
- Or install once: `uv tool install git+https://github.com/midiexiangdeliren-crypto/specripple`, then call `specripple <command>`
- `uv run specripple` only works inside the specripple source checkout. When the working directory is not this project's root, pass the project explicitly: `specripple <command> --root <path to project root>`.
<!-- specripple:end -->
