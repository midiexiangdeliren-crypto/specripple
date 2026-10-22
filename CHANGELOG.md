# Changelog

Not published to PyPI (maintainer decision); install via
`uv tool install git+https://github.com/midiexiangdeliren-crypto/specripple`.

## v0.4.0 (unreleased, in tree)

The evidence layer: an item is no longer "verified" because it has an `accept`
field. It is verified when a command ran, produced the expected result, and
demonstrably read the code the item governs. Anything short of that is reported
as `unverified`.

### Added

- Acceptance executor: fixed working directory, isolated environment, 120s
  timeout (recorded as `rc=124`), concurrent runs (`--jobs`, default 4)
- `freeze --topic <t>`: writes `docs/specs/<t>.lock.json` with each `accept`'s
  digest, the scope entry, the body digest, symbol signature snapshots, and the
  digests of the assertion files pytest collected. Refuses to freeze while an
  accept fails (override with `--force`)
- `review [--out REVIEW.md]`: runs L3 and writes the seven-section review
  package, plus the four numbers (`ΔLOC`, `blast_ratio`, `unverified_ratio`,
  `review_surface_ratio`)
- E12 (accept fails / times out), E13 (no accept, or an accept that never
  touches its scope ⇒ warning + `unverified`), E14 (accept digest or assertion
  file digest differs from the frozen value)
- `check --level l0|l1|l2|l3`; `--level l3` is the only one that spawns
  processes, and `l2` now prints an explicit "N active item(s) NOT verified"
- `inject_drift.py`: control case + four injected drifts, all detected
- 25 tests in `tests/test_evidence.py`; `testpaths` now includes them

### Changed

- E12/E14/E16 are excluded from the baseline: they describe a present fact, so
  exempting them would authorise a permanently violated spec
- `parse_scalar` only unwraps a quote pair that encloses the whole value; a
  shell command such as `"python.exe" -c "..."` was being silently corrupted
- `tools/planctl.py` (the vendored copy the hook actually runs) is refreshed and
  now guarded by a test that compares it byte-for-byte with the source

## v0.3.0 (2026-10-22)

Distribution is CLI-only from here. The skill chain — self-contained package,
host installer, bundled runtime — is removed; what remains is a command line
tool plus a lifecycle gate.

### Removed

- `build-skill` and the self-contained skill package (skill files, bundled
  runtime, fingerprint manifest, zip output)
- `init --host codex|claude`: no more `.agents/skills/` assembly, no AGENTS.md
  marker block, no `.agents/specripple-manifest.json`, no `.claude/` shim
- `src/specripple/skills/`, `skillbuild.py`, `init_host.py` and the four test
  modules that covered them (distribution, init-host, skill, skill-package)
- wheel `force-include` of the runtime build inputs, which existed only so the
  installer could bundle a runtime

### Added

- `planctl` v2 structural layer: `docs/specs/` items whose `scope` binds them
  to code symbols, E9 (required fields, unique ids, supersede targets) and E10
  (scope exists, `#symbol` really defined, no symbol with two active owners)
- `spec-init` / `spec-check` / `bind` commands; `.specmap.json` carries symbol
  spans for the boundary checks that come next
- 22 tests for the above; acceptance commands are parsed and indexed but never
  executed (L1/L2 only)

### Changed

- `check()` and project discovery treat a `docs/specs/`-only tree as a governed
  project; repositories without `docs/specs/` behave exactly as before

## v0.2.0 (checkpoint commit 1dd3103, 2026-09-20; tag and release pending maintainer)

Skill-first product release: the three host skills merge into a single
`specripple` skill with a self-contained bundled runtime, a
fingerprint-manifest installer, and onboarding flows.

### Added

- Single skill entry `src/specripple/skills/specripple/` (SKILL.md +
  `scripts/run.py` self-contained launcher + references + templates). The
  former three-skill set is archived verbatim under `src/specripple/legacy/`,
  including the e49998a release variants so migration matches every released
  revision, not only the latest text.
- `specripple build-skill`: assembles the self-contained distribution package
  (skill files + bundled runtime: pyproject.toml + uv.lock + src/specripple +
  VERSION) and verifies it against an explicit required-file manifest. The
  installer reuses the same assembly plan.
- Wheel installs bundle the runtime too: the wheel force-includes the
  runtime's build inputs as `specripple/_runtime_src/` package data, and
  `init` assembles the runtime from a fallback chain (source checkout ->
  installed skill's own runtime -> wheel payload), so the installed skill's
  `run.py` works without any global CLI.
- Onboarding flows (`references/onboarding.md`): four first-touch paths,
  including minimal entry onboarding for a plain project.
- Installer manifest `.agents/specripple-manifest.json` (version + per-file
  sha256) with a reinstall guard: unmodified managed files upgrade, files the
  user modified (or of unknown origin) are kept and reported as conflicts,
  never overwritten. Legacy three-skill migration: unmodified skills are
  removed, modified ones kept with a conflict report. `--remove` and
  `--dry-run` semantics; Claude mirror + `/specripple` command cleanup.
- `tests/test_distribution.py`: real-distribution-path regression — build
  wheel -> install into a fresh venv -> `init` a temporary business project ->
  run the installed skill's `run.py` and assert success (0), gate-failure (1),
  and config-error (2) exit codes.
- Docs restructure: architecture / development-plan / migration / roadmap +
  `docs/archive/pre-skill-product/` (byte-identical archives of superseded
  planning docs); bilingual skill-first READMEs.

### Fixed

- Reinstall no longer overwrites user-modified managed files (previous
  installer only consulted fingerprints on `--remove`).
- `init`-installed skill runs standalone: the bundled runtime was missing
  outside source checkouts and `run.py` exited 2.
- Legacy migration recognition covers all released legacy revisions.
- import-speckit: `##`/`###`-level Acceptance Scenarios headings are
  recognized before story-boundary logic; acceptance content no longer leaks
  into the "spec overview" section.
- Install docs: the zip's top-level directory is `specripple/` (not
  `skills/specripple/`); `index` writes `index.json` at the project root; the
  `command` checker does not fail on empty stdout (nonzero exit only);
  architecture no longer implies a PyPI `uvx specripple`.

### Tests

- 150 green, including the real-distribution e2e. Host replay evidence for
  the new single skill (plain project -> init -> codex exec onboarding ->
  requirement change to green gates) lives in `manual-tests/skill-run/`.

## v0.1.1 (git tag v0.1.1)

Maintenance round (commit 6d996a4): unified verify exit semantics, stricter
verify config validation, Spec Kit official-format compatibility,
`detect --fail-on` gate, install commands switched to git direct install
(no PyPI). Followed pre-0.2.0 by the import boundary fix above.

## v0.1.0 (git tag v0.1.0)

Initial release after the align-kit -> specripple rename (commit 6c7631a):
deterministic core CLI (index / impact / detect / verify / import-speckit /
demo / init), schema v0 entry repository, six detection rules, dual-group
assertions with the command checker, demo project with real code, three-host
install.
