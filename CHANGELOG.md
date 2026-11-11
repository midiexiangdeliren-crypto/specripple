# Changelog

Not published to PyPI (maintainer decision); install via
`uv tool install git+https://github.com/midiexiangdeliren-crypto/specripple`.

## v0.6.0 (2026-11-06)

The release that makes the gate *binding* rather than advisory. Two threads run
through it: evidence that expires instead of being believed, and decisions that
have to be recorded instead of remembered.

Highlights, in the order the work happened:

- **change-set layer** (the v0.5.0 section below): a spec item now says which
  code may move, not only what should be true — E11/E15/E16/E17/E18.
- **gate correctness (P3.1)**: E9 fence identity, whole-hunk containment, untracked
  code in the change set, `--native-tests` actually wired to E16.
- **accepted evidence (P5–P5.1)**: `review` writes `.planctl-hook/evidence.json`;
  `check --require-accepted` refuses stale or incomplete evidence; `install-hooks
  --require-accepted` refuses to install a hook that would block immediately.
- **whitelist accept runner (P5.2)**: `shell=False` + argv, shell metacharacters
  refused; `--accept-runner shell` keeps the old escape hatch.
- **L0 transactions (P5.3)**: `close`/`adopt`/`write_meta`/move ledger commit
  through `FileTxn`, which snapshots and rolls back in reverse on failure.
- **source mapping (P6)**: `sources:` on an entry, so `impact` yields file paths
  with provenance; D7 (stale path) and D8 (outside the repo).
- **candidate record and report (P7)**: `.specmap/candidates.json` holds
  changed/checked/unconfirmed; `report` returns failed / evidence-insufficient /
  passed and never folds silence into a pass.
- **assertion baseline (P8)**: the assertion set is frozen; deleting or loosening
  one is blocking drift with an old → new diff, and a widening needs `--reason`.
- **entry-level git baseline (P9)**: `changes` maps a diff back to entry ids, and
  `impact` falls back to a deleted entry's baseline copy so its edges survive.

CI now runs `review --native-tests` and `check --level l2 --require-accepted`, so
a green self-hosting job means the accepts ran and the evidence is fresh. This
also includes the fixes those runs exposed: the collect-only probe no longer
shares the accept's `--basetemp` (pytest empties it at session start), and no
accept runs the whole suite (that would freeze every test file as a witness).

Suite: 302 passed. Gate: 13 active items, 13 verified, evidence accepted.

### After the v0.6.0 tag (2026-11-11)

Three follow-ups, all found by using the gate on this repository:

- **`.tex` is prose.** A manuscript lives next to its `.md` draft under `paper/`;
  the Markdown was already excluded from the change set while LaTeX counted as
  code, so writing the paper tripped E11/E15/E18. `PROSE_SUFFIXES` now includes
  `.tex` (SPEC-102/A3).
- **The native oracle covers the whole suite.** CI has passed `--native-tests`
  since 2026-11-06, but with `planctl/tests` only; `tests/` holds the product
  regressions, so a break there was invisible to `review`. The job now runs
  `pytest -q` (302 tests, ~78s, still inside the 120s budget), and SPEC-101/A6
  pins CI and the README to the same string.
- **Five plan topics were re-reviewed.** Their declared targets moved in the
  October–November commits (P6–P9, MIT), so each changelog records what was
  re-read and `updated` moves forward. `check --level l2` is back to
  0 error / 0 warning.

`experiment6/` (the cross-model probe) also enters the change-set gate under
SPEC-701: the scripts and the reduced matrix are audited, but the experiment's
conclusions are deliberately not asserted there. Compiled PDFs under `paper/`
and the generated `SPEC-DELTA.md` are ignored as build output / per-turn state.

Suite: 302 passed. Gate: 14 active items, 14 verified, evidence accepted.

## v0.5.0 (bundled into v0.6.0)

The change-set layer: a spec item no longer just says what should be true, it
says which code is allowed to move. A turn is now allowed to change code only
where a *changed* item's scope points, and only within a budget derived from how
many items changed.

### Added

- `delta`: writes `SPEC-DELTA.md`, the task package handed to the agent. Items
  are classified as `exec` (accept/scope/status changed), `textual` (prose
  changed, accept did not, declared `textual: true`), or `unsupported` (prose
  changed with no executable consequence -- an error). Includes the allowed
  symbols, the ΔLOC budget, the protected paths, and slices of the in-scope
  code only
- `expand --item <id> --add <sym> --reason "…"`: requesting a wider scope,
  recorded as a proposal; `--apply` writes it into the spec, `--list` shows what
  is pending
- E11 (a diff hunk outside every changed item's scope; also fires for protected
  paths and for deletions that no file-level scope covers), E15 (code moved with
  no exec item, or an item whose prose changed but whose acceptance did not),
  E16 (a failing accept on an item that did not change is a regression, not a
  mismatch; the project's own suite via `--native-tests`), E17 (a public symbol's
  signature changed or disappeared without being claimed), E18 (ΔLOC over
  `max(40, 40 × exec items)`, or a single file losing > 40% of its lines)
- E14 gains a third half: a lock file that changes while its spec does not is a
  rewrite of the frozen acceptance, not a freeze
- `REVIEW.md` sections 4 and 5 now carry real data, and say "not evaluated"
  rather than staying silently empty
- `inject_scope.py`: control case + seven injected drifts, all detected
- 28 tests in `tests/test_change.py`
- Self-hosting: `artifacts/`, `assertions.yaml` and `tools/check_archive_checksums.py`
  now live in this repository, so `specripple index / detect / verify` run where
  the code lives instead of in a directory git cannot see
- `docs/specs/windows-encoding.md`: the repository's first real topic. Two items
  (the Windows decoding contract, the v0.5.0 version facts) frozen after their
  acceptance commands passed; `REVIEW.md` reports 2 verified, 0 unverified
- `.github/workflows/ci.yml`: pytest on ubuntu / windows / macos, plus a
  self-hosting job that runs `index`, `detect --fail-on HIGH`, `planctl review`,
  `verify`, `spec-check` and `check --level l2`
- `LICENSE` (MIT), `license = "MIT"` in `pyproject.toml`, and a README pointer;
  `tests/test_release_state.py` turns a missing or contradictory declaration red
- Tests: `planctl/tests/test_windows_encoding.py` (three regressions, all red on
  the pre-fix HEAD) and `tests/test_release_state.py` (pyproject, uv.lock and
  CHANGELOG must agree on one version)

### Changed

- Item classification is now relative to the **committed** spec, not the lock.
  A human re-freezes after editing the accept, so a lock-based baseline reports
  "no change" at exactly the moment the gate needs to see one. The lock is the
  baseline for E14 ("is this the assertion we agreed to"); the commit is the
  baseline for E11/E15 ("what did this turn ask for")
- `check --level l2` (the hook default) now includes E11/E15/E17/E18: one diff
  plus one AST pass, which is what a hook can afford
- A project nested inside someone else's repository no longer reads the outer
  `git diff`; it falls back to the lock baseline, which is weaker but not wrong
- `parse_unified_diff` resolves the path of a deleted file from its `---` header
  (a `+++ /dev/null` header carries no identity)

### Fixed

- E9 now requires the fenced `id` and rejects a heading/fence mismatch. The
  heading used to be the only identity, so an item with no `id:` inside its
  block -- or two different ids -- passed structural validation silently
- E11 now requires the whole hunk to be contained in an allowed scope range
  instead of accepting any intersection. One in-scope line can no longer carry
  an edit across the boundary into an adjacent, unowned function
- Untracked files are part of the change set. `git diff HEAD` never sees them,
  so a new unstaged code file used to bypass E11/E15/E18 entirely. Ignored and
  prose files stay excluded; empty and binary files remain visible as
  file-level changes rather than disappearing at ΔLOC=0
- `check --level l3 --native-tests <cmd>` now actually passes the command to
  E16; the option was registered but dropped between `cmd_check` and
  `check_evidence`
- Windows: `git_output` decodes git's UTF-8 output explicitly instead of using
  the cp936 locale, so a Chinese spec body no longer looks changed and E15
  stops firing on an untouched item
- Windows: the hook's JSON decision is ASCII-safe and both hook streams are
  reconfigured to UTF-8, so hosts and tests reading the pipe as UTF-8 no longer
  hit `UnicodeDecodeError`

### CI round (2026-10-28, first real run of `.github/workflows/ci.yml`)

The workflow had never executed; it ran once and went red in two places. Both
were real, neither was a rule doing the wrong thing.

- Cross-platform: `discover_projects` sorts its traversal and its result. `os.walk`
  returns whatever order the filesystem prefers (insertion order on APFS,
  usually directory order on ext4), so the finding order — and therefore
  `errors[0]` — differed between a laptop and CI. macOS was the only leg that
  went red, which is exactly what a platform-dependent report looks like.
- Self-hosting job: `fetch-depth: 0`. `verify` runs
  `tools/check_archive_checksums.py`, which resolves archived files with
  `git show <commit>`; a depth-1 checkout turns that into exit 2 on the first
  run. The job now also has a comment saying why.

While fixing those, four faults that only show up when the gate reviews itself:

- `REVIEW.md` and `SPEC-DELTA.md` are generated by the gate on every run. They
  were counted as code, so the `check --level l2` step after `review` reported
  E11 against the report the previous step had just written. Generated reports
  are now excluded (`GENERATED_FILES`).
- `budget:` on a spec item: a deduplication or a rename moves more lines than
  the change of meaning justifies, and the only honest place to grant that room
  is the spec diff a human reviews. The per-item value replaces the flat
  `40 × exec items` for that item; the default is unchanged.
- A vendored copy is not a second change. `tools/planctl.py` is byte-identical to
  `planctl/planctl.py`, so any edit to the tool used to demand that an unrelated
  item's scope be widened — and declaring the mirror twice trips E10 instead.
  E11/E17 now let a changed file inherit an allowed file's scope when the two
  were already identical before the change and still are after it.

### Added

- `delta` writes a "正文变化（before / after）" section: a line-level `difflib`
  diff per changed item, `n=0`, truncated at 24 lines. Previously the task
  package said "正文变化" and left the agent to guess which sentence moved.
- `review --affected-only` skips unchanged items whose scope files did not move
  in this turn, and lists them as skipped. It refuses to run without
  `--native-tests`: when nothing independent runs, "skipped" means "not looked
  at", not "fine".
- Spec accepts in this repository pass their own `--basetemp`, because the
  product runs accepts concurrently and `planctl/pytest.ini` pins one path.

### Tests

- 248 green (`uv run --no-sync pytest -q`) after merging the 2026-10-31 gate
  correctness work with the remote plan-layer and release changes. The newest
  local tests pin E9 fence identity, hunk containment,
  untracked/empty/binary code, ignored and prose exclusions, file-level
  authorization for a new file, and the CLI E16 wiring. Earlier in v0.5.0: a
  macOS-shaped discovery-order test, generated-report exclusion, prose
  before/after, the `--affected-only` refusal and skip paths, the per-item
  budget override, and dotfile path normalization.
- CI: run 40660474405 is green on all four jobs (ubuntu / windows / macos
  pytest + self-hosting gates). Two rounds were needed; the second fixed accepts
  that used a nested `--basetemp` (pytest does not create missing parents, so
  every fixture errored on a clean checkout) and `lstrip("./")`, which ate the
  leading dot of `.gitignore` and `.github/...`. The commit that recorded the
  run (3a0e2b5) also passed all four jobs: run 40661178292, checked through the
  GitHub API on 2026-10-30.
- `planctl/tests/test_planctl.py` lost 161 lines of duplicated tests: the hook
  helpers and five multi-project tests had been pasted twice, and the second
  copy silently shadowed the first (pytest only collects the last definition).

### First plan → spec → code → evidence loop (2026-10-30)

`docs/plans/` now exists at this repository's root for the first time, so
`check --level l2` stopped returning the E0 "no plan documents" warning and
started reading the plan tree. That activation exposed three real faults; each
was fixed behind a frozen item and its own red-then-green test.

- `REVIEW.md` title (SPEC-201): `review` used to take the checkout directory
  name, so the same commit produced `# REVIEW — align-kit` locally and
  `# REVIEW — specripple` in CI, and the two files could not be diffed. The
  default is now the `[project].name` from `pyproject.toml`, falling back to
  the directory name; an explicit `--title` still wins. Red proof: one failing
  and two passing tests against the pre-fix code.
- Generated binding index (SPEC-102 widened): `bind --write` rewrites
  `.specmap.json` at the root, then the `check --level l2` that follows reported
  E11 against it — the same mistake `REVIEW.md` and `SPEC-DELTA.md` had made.
  The root file is now classified as generated output; a nested copy of the same
  name is still ordinary code, because planctl only maintains the root index.
- Reference scan scope (SPEC-301): E6/E7/E8 read fixtures, the historical
  `spec-coding-migration/` snapshot, test data, ignored `.pytest-tmp*` and
  `.workbuddy` trees, and doc examples — 448 E7 errors on the first run. Hidden
  directories are no longer live files, and a root `.planctlignore` declares
  root-relative prefixes the project considers non-live (`#` comments, one
  entry per line). The ignore file affects only the reference scan and project
  discovery; `docs/plans` and `docs/specs` are always loaded, because an
  authoritative document cannot be ignored. `install-hooks` no longer prints a
  literal example plan path that the scan itself would flag.
- `HYGIENE_FILES` now includes `.planctlignore`: the gate's own configuration
  is not an unrequested code edit.
- Result: `check --level l2` went from 448 errors to 0 errors / 0 warnings;
  `spec-check` 6 items, 0 errors; `review` 6 verified, 0 unverified, native
  pytest PASS; `specripple verify` PASS 29 assertions.
- Tests: 232 green (`uv run --no-sync pytest -q`), up from 225. New: the three
  title tests, the `.specmap.json` exclusion, the ignore-file scan, the hidden
  directory scan, and `discover_projects` honouring the ignore file.
- Three tasks closed with `planctl close --outcome merged` and archived under
  `docs/plans/archive/`; the three topic documents are at version 2.
- ~~Known issue, not fixed in this round: `cmd_close` treats any full-width left
  parenthesis in the 结论 section as an unfilled placeholder and refuses to
  close. The workaround was to write the conclusions without that character.~~
  Fixed on 2026-10-30 by SPEC-401: `conclusion_text` reads the whole-line
  `## 结论` section and merges are refused only when it is missing, empty, or
  still carries the `new-task` template line; punctuation is unrestricted, and
  a backticked mention of the heading inside prose is not a conclusion section.
  Five new regressions (six under `-k conclusion`); the `close-conclusion`
  topic is frozen as SPEC-401.

### Experiment 5 pilot: does gate feedback reduce false green? (2026-10-30)

`experiment5/` is a pre-registered pilot (protocol and every input frozen by
sha256) that runs four pricing-library change tasks under three conditions:
A bare task, B with an executable spec in the tree, C with the spec plus an
automatic acceptance gate that feeds failures back for up to two retries. The
24-run matrix (4 tasks x 3 conditions x 2 repetitions) produced A 112/134
assertions with 8 false greens and 2 visible-test regressions, B 133/134 with
1 false green, and C 134/134 with none. Every C run passed on its first turn,
so the feedback channel never fired; C's edge over B is a single assertion,
which the report marks as insufficient to attribute to feedback. A post-hoc
rescue probe timed out at 900s and is recorded as inconclusive. Raw results and
the report are under `experiment5/results/`; no product code changed.

### Experiment 5B: feedback specificity probe (2026-10-31)

The main pilot could not attribute C's one-assertion edge to feedback because every
C run passed on the first turn. `experiment5/PROTOCOL5B.md` therefore injects one
known hidden-test failure into each task's reference solution and gives the same
tree exactly one retry: generic "not accepted, fix it" (G) or the actual gate
report (R). Inputs are frozen by `freeze5b.json`; 16 runs (4 tasks x 2 conditions
x 2 repetitions) completed on codex 0.162.1.

Both conditions repaired **8/8**, with 0 false-done and 0 visible-test
regressions. R's median time was 116.1s vs G's 141.8s, while median tokens were
304,328 vs 294,018. The pre-registered verdict is **no evidence** for a repair-rate
gain: single-point faults are too easy for this model, so the ceiling moved rather
than disappeared. This is a negative result, not support for adding more feedback
prompting. Raw results and `REPORT5B.md` are under `experiment5/results/feedback5/`;
the reporting-field correction is recorded in `DEVIATIONS5B.md`.

### Accepted evidence gate (2026-11-01)

`review` now writes `.planctl-hook/evidence.json` atomically: a versioned snapshot
binding the verdict to the current spec/lock digest and to the contents of every
active scope file. The new opt-in `check --level l2 --require-accepted` consumes
that snapshot without executing accepts and reports E19 when it is missing,
malformed, stale, unfrozen, contains errors, or leaves any active item
unverified. Committing the reviewed tree does not invalidate it; editing specs
or scoped code does. E19 is never baselined.

This is a freshness gate, not a signature or a human approval: an agent can
still run `review` itself, and `freeze` remains the human action. The default
check path and projects without `docs/specs/` are unchanged. Eight regressions
cover fresh evidence, post-review commits, stale specs/code, failed review,
malformed/unfrozen evidence, v1 no-op, and baseline exclusion.

The Stop hook can consume the same snapshot: `install-hooks --require-accepted`
refuses to install until the evidence is currently accepted, then writes
`.planctl-hook/config.json`. The hook reads that config and passes the flag into
the existing L2 check; it never executes accepts. A malformed config is treated
as disabled and reported on stderr, so a broken config cannot masquerade as
accepted. Uninstall removes the config but leaves the evidence and specs.
Four hook regressions; suite: 260 green.

### Whitelist accept runner (2026-11-01)

Accept commands no longer default to an arbitrary `shell=True` string. The
default runner splits argv with `shlex`, rejects shell operators, and only
starts a basename from a small allowlist (`pytest`, `python`, `uv`, `npm`,
`cargo`, `go`, `make`, etc.). Rejected commands return `126` before any process
starts and become E12. `--accept-runner shell` preserves the old escape hatch
for projects with genuinely custom commands. The runner is wired through
`check`, `review`, `freeze`, pytest collection probes, and native tests.

This is a guardrail, not a sandbox: `python -c` and package runners can still
execute project code, and a lookalike binary in `PATH` is not detected.
Five regressions; suite: 265 green.

### Atomic L0 document transactions (2026-11-02)

`close`, `adopt`, `write_meta`, and the move ledger no longer write multiple
files sequentially. `FileTxn` snapshots every touched path, commits each file
with an atomic replace, and restores all snapshots in reverse order if a later
step fails. It also removes directories created by the failed transaction and
reports an incomplete rollback explicitly. The guarantee is process-level, not
crash-level: a killed process cannot execute an in-memory rollback.

Two failure-injection tests cover the close archive/delete boundary and the
adopt source-delete boundary. The human-owned spec set was expanded and
re-frozen: 9 active items, `review` 9 verified, evidence accepted, and
`check --level l2 --require-accepted` green.

### Acceptance budgets are now visible in the timeout message (2026-11-02)

`SPEC-101/A2` ran four test files in one command and timed out at 137.6s
against the default 120s budget, which blocked `freeze` and `review` unless
someone remembered `--accept-timeout`. The command is split into A2/A3 so each
acceptance fits the default budget; that is a spec-writing constraint, stated
in the spec itself.

`describe_run` also no longer reports the elapsed time as if it were the limit:
`AcceptRun` carries the budget it was given, and a timeout reads
`timed out after 137.6s (limit 120s)`. Without a budget it reports elapsed time
only. Per-entry `accept[].timeout` is not implemented — it would change the
spec schema and the freeze semantics together. One regression. Suite: 269
green.

### Declared sources turn an impact set into a file list (2026-11-03)

`impact` answered "which artifacts are affected" but not "which files do I
touch", so the candidate set still had to be translated by hand. Entries may now
declare the code and tests they govern:

```yaml
sources:
  - src/refund.py
  - tests/test_refund.py
```

`impact --json` gains per-node `sources` and a top-level `files` list of
`{path, via}` — `via` names the artifacts that claimed the file, and the root
item is included because changing an item usually touches what it governs. The
human output appends a `files (n)` block. Two diagnostics cover the failure
modes of a declaration: D7 `SOURCE_MISSING` (MEDIUM, the path is stale) and D8
`SOURCE_OUT_OF_ROOT` (HIGH, absolute/drive/`~`/`..`, refused rather than
resolved — an impact list that points outside the repository is not reviewable).

This is a declaration, not a discovery: nothing infers that a file implements an
entry, globs are not accepted (a glob turns the file list into a search result
and the evidence disappears), and `sources` does not feed `verify`. Projects
without the field behave as before; `index.json` gains an empty `sources` key.
Eight regressions in `tests/test_sources.py`.

### Candidate decisions are now a file, and the report will not call silence success (2026-11-03)

`impact` produced a candidate set that only lived in the terminal, so "which
candidates did anyone look at" was answerable by nobody. `impact --record`
merges the set into `.specmap/candidates.json` with every new candidate
`unconfirmed`; `candidates --set ID=changed|checked --note "…"` records a
decision. Re-recording never resets an existing decision, and a state change
without a note is refused.

`specripple report` returns one verdict over three inputs, ordered on purpose:

    failed                a HIGH/CRITICAL finding, or a failing assertion
    evidence-insufficient no record, an unconfirmed candidate, an artifact
                          that vanished from the record, or verify unavailable
    passed                nothing wrong and every candidate decided

`evidence-insufficient` exists so that a green `detect`/`verify` cannot be read
as "everything was covered". A candidate whose artifact no longer exists is
listed as `vanished` rather than dropped: silently forgetting is exactly the
failure mode the record is meant to prevent.

Not done: inferring states from the working tree (a modified file does not prove
an artifact was covered), storing a timeline (that is the VCS's job), and
writing decisions into the rebuildable `.specmap.json`. Eight regressions in
`tests/test_candidates.py`; suite: 285 passed.

### The assertion set itself is now frozen, not just executed (2026-11-03)

`verify` answered "is anything failing". It could not answer "did someone delete
or loosen an assertion", because it always judged the current file. The set is
now frozen in `.specmap/assertions-baseline.json` (committed), and `verify`
compares before it executes:

    added      a new assertion -- printed, not blocking
    removed    frozen but gone -- blocking, exit 1
    modified   same target, different content/checker (a loosening) -- blocking,
               printed as `file_contains … -> file_exists …`

Identity is the normalised field tuple, not the line number: reordering is not a
change. The only way past a removal or modification is to say why:
`verify --freeze-baseline --reason "…"`, which rewrites the baseline and stores
the reason. A missing baseline does not fail the run (existing projects keep
working) but prints that `pass_to_pass` is unprotected, and `report` calls that
`evidence-insufficient`. A corrupt baseline is a configuration error (exit 2),
never silently "no baseline" -- corruption is what tampering looks like.

Not done: judging whether an assertion is strong enough (the tool cannot know),
hashing the files the assertions point at (that is what running them is for),
and rewriting the baseline from CI (every widening should be a human commit).
Seven regressions in `tests/test_baseline.py`.

### Entry changes come from a revision, and a deleted entry still has edges (2026-11-03)

Every command read the working tree, so "which entries did this change touch"
was a question for the human, and a deleted artifact made `impact` fail with
`unknown artifact id` — precisely when "who still points at it" matters most.

`changes [--since REV]` maps `git diff --name-status` over `artifacts/` back to
entry ids as added/modified/deleted, and merges in `git ls-files --others`:
a new entry is untracked, so `git diff` never mentions the most common case.
Renames read as deleted + added, which is honest about which id stopped existing
under its old path.

`impact <ID> --since REV` falls back to the baseline copy when the id is gone.
The computation needs both halves: outgoing links from the frozen entry, reverse
`depends_on` edges from the current tree. Output marks `(deleted at REV; impact
uses the baseline entry)` and the JSON carries `historical: {rev, deleted}`.

Not done: reading code diffs (that is planctl's change set, and the two should
not impersonate each other), following renames as one event, and guessing in a
non-git directory — `changes` exits 2 there, `impact` keeps its old behaviour.
Eight regressions in `tests/test_gitbase.py`.

## v0.4.0 (bundled into v0.6.0)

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
