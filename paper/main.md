# Turn-Boundary Gates for LLM Coding Agents: What a Stop Hook Can and Cannot Enforce

*Draft v0.1 — 2026-10-19. All numbers in this paper are reproducible from the artifact in the same repository
(`experiment/`, `experiment2/`, `experiment3/`, `experiment4/`, `planctl/`, `migration/`).*

---

## Abstract

Coding agents increasingly report completion in prose ("implemented and verified") while the
repository state they leave behind is not machine-checkable. A natural remedy is to attach a
*gate* to the agent's turn boundary: before the agent is allowed to stop, a hook runs a checker,
and if the check fails the agent is re-entered with the findings. We build such a gate for one
concrete invariant family — the lifecycle state of plan documents — and evaluate it in three
ways: 35 recorded agent trajectories across three pre-registered studies, a counterfactual replay
of the gate over the final state of 18 of those trajectories, and one migration of a real
233-file repository. We also measure whether the gate runs at all, and report a result we did not
expect: on a session with a valid configuration the host dispatched the boundary six times and
spawned the gate once, with no warning on the five misses. Three results stand out. First, adding artifact tooling did not change
correctness on any of the 35 trajectories; the agents solved the tasks with or without it, so the
artifact layer is not the binding constraint for a frontier model on these tasks. Second, a
deployed gate must carry a *baseline* of pre-existing debt (our own workspace has 49 pre-existing
violations across 29 projects); with that baseline the gate blocked **0 of 18** trajectories,
because no trajectory ever *added* an inconsistency — they either left pre-existing ones alone or
removed them. Third, the same gate without a baseline blocked 6 of 18, and all six blocks were for
missing metadata rather than for the defect that actually harmed output. We conclude by measuring
the coverage–independence trade-off we previously only asserted: when six assertion suites of
different provenance judged the same twenty-four artifacts blind, coverage separated false greens
almost completely — the two suites that assert only shape killed 0.00 and 0.09 of 32 mutants and
passed twelve and ten of the twelve injected defects, while suites killing 0.91–0.94 misjudged three
artifacts of twenty-four — whereas removing authorship independence, manipulated directly, cost two
judgments in twenty-four. A fourth study then took the experimenter out of the loop: a deterministic
random mutator over the same artifacts produced a defect pool nobody curated (42 behavioural and 26
crash-class artifacts, 480 judgments), and the cliff extrapolated — high-coverage suites 0.07 false
greens on behavioural defects against 1.00 for the shape-only suites — but the zero did not: defects
outside the specification's pinned examples lift the high-coverage side from 0.00–0.08 to 0.07–0.14,
so the altitude of the cliff is a property of how far the specification pins behaviour down, not of
the instrument alone.
The trade-off is real but asymmetric: coverage is the precondition, independence a refinement. A
usable gate must still choose invariants that are both mechanically decidable and causally tied to
downstream harm, and must measure *progress*, not merely the absence of new debt.

**Keywords:** coding agents, verification gates, specification drift, test oracle problem,
lifecycle hooks, agent evaluation

---

## 1 Introduction

An agent finishes a task and writes: *"Implemented. All tests pass. Documentation updated."*
Whether that sentence is true is, today, an act of faith. The usual remedies are prompt
discipline ("remember to update the docs") and post-hoc review. Both fail in a specific way:
they are evaluated by the same party that produced the work.

A third remedy has become available with the rise of agent runtimes that expose lifecycle hooks.
Runtimes now emit a `Stop` / `SubagentStop` event when the agent believes it is done, and a hook
may return a *blocking* decision together with a message; the runtime then re-enters the agent
with that message. This converts "did you really finish?" from a social convention into a
control-flow edge. We call this a **turn-boundary gate**.

This paper asks what such a gate can actually enforce. We do not propose a new model or a new
alignment algorithm. We take one invariant family that is fully mechanically decidable — the
lifecycle state of plan documents in an agent-written repository — implement the gate end to
end, deploy it on a real workspace, and then measure three things: (i) whether gating changes
what agents produce, (ii) what a deployed gate actually blocks, and (iii) which classes of
inconsistency remain invisible to it.

The invariant family is chosen because the underlying problem is well documented in practice:
in spec-driven workflows an agent writes a plan, the plan is superseded by a second plan, the
old one is never retired, and a comment or an `AGENTS.md` still points at it. GitHub's Spec Kit
discussion "Evolving specs" records exactly this, including a QA team filing bugs against stale
acceptance criteria and maintainers conceding that synchronising code back into the spec is
"manual discipline" [SpecKit152]. The failure is not that agents cannot read; it is that *nobody,
human or machine, can answer "which plan is authoritative" without reading all of them*.

**Contributions.**

1. **A gate design that survives contact with real repositories** (§4): invariant set, baseline,
   ratchet, block budget, event de-duplication, multi-project roots, and six deployment pitfalls
   that each produced a *silent* failure (installed, configured, never runs).
2. **A measurement of what a deployed gate blocks** (§6.2): a counterfactual replay over 18
   recorded trajectories showing that a baseline-diff gate blocks 0/18, while a full gate blocks
   6/18, all for metadata rather than for the defect that mattered. To our knowledge this
   asymmetry has not been quantified before; it follows from the fact that agents *fail to fix*
   rather than *introduce* inconsistencies.
3. **A negative result with a stated ceiling** (§6.1): across three pre-registered studies
   (35 trajectories, three task families, two real repositories), artifact tooling changed no
   correctness outcome. We report this as a ceiling-limited null, not as evidence of uselessness,
   and we use it to argue where evaluation effort should go instead.
4. **A measurement of the coverage–independence trade-off** (§7), which earlier drafts only argued.
   Twenty-four artifacts judged blind by six suites of different provenance show that the two ends
   of the axis are not symmetric: the two suites that assert only shape killed 0.00 and 0.09 of 32
   mutants and passed twelve and ten of the twelve injected behavioural defects — an instrument
   that cannot see a value is blind to precisely the semantic faults that hurt most — whereas
   authorship independence, manipulated directly by pitting a specification-only suite against the
   agent's own tests on identical artifacts, moved two judgments in twenty-four. We report that
   null, withdraw the "second axis" framing, and keep independence as necessary but not sufficient:
   the oracle problem is structural even when it is not measurable at this scale.

**What we do not claim.** We do not claim the gate improves code correctness (it does not, in our
data), nor that it reduces review effort (we did not measure reviewer time), nor that our results
transfer to weaker models or to repositories an order of magnitude larger (we did not test them).

---

## 2 Background and related work

**Spec-driven development (SDD).** SDD pipelines (Spec Kit, OpenSpec, BMAD, and similar) turn an
intent into a chain of artifacts — requirements, spec, plan, tasks, constraints — and then into
code. Comparative studies of these frameworks classify them by artifact semantics and rigor
levels (spec-first / spec-anchored / spec-as-source) and list *spec-to-code drift* and the absence
of end-to-end benchmarks as the field's principal risks [Piskala26, Prompt2Process26]. The
pipelines, however, are one-directional: none of them defines what happens to the artifacts when a
requirement changes afterwards.

**Change impact analysis.** The closest academic neighbour is LLM-driven change impact analysis:
ProReFiCIA detects which *other requirements* a requirement change affects, reaching 85.7% recall
(95.8% with retrieval) on an industrial dataset while asking engineers to review ≈3% of the
requirement set [ProReFiCIA25]. TraceLLM recovers requirement–design–test trace links with
prompting [TraceLLM26]. Classic CIA and requirements-traceability reference models predate LLMs
and operate on code-level dependency graphs [BohnerArnold96, RameshJarke01]. All of this work
stops at *detection inside one artifact class*; none of it propagates into plans, task lists, or
code, and none of it takes an action at the end of an agent turn.

**Consistency detection.** CASCADE generates tests from documentation and cross-validates them
against code, finding 13 previously unknown bugs in real projects [CASCADE26]. Gong et al.
quantify message–code inconsistency in 23,247 AI-authored pull requests and show that
inconsistent PRs are 51.7% less likely to be merged [PRMCI26]. Both stop at reporting. Our gate
takes the next step — it blocks and re-enters the producer — but only for invariants that are
mechanically decidable, which excludes everything CASCADE and Gong et al. measure.

**Agent self-verification.** That LLM agents are poor judges of their own output is well
established outside software engineering: self-critique without external signals tends to confirm
rather than falsify [Reflexion23], and role-structured pipelines inherit the same weakness
[MetaGPT24, ChatDev24]. In software engineering the practical form of the problem is the
*oracle problem*: for many properties there is no independent decision procedure, so "tested"
degenerates into "the tests we could write passed" [Weyuker82, Barr15]. Our pilots reproduce this
inside an agentic workflow and give it a name and a measurement (false green, §7).

**Turn-boundary enforcement.** Runtime hooks are an engineering feature, not yet a research topic.
The mechanism we rely on is documented in the runtime's own source: a `Stop` event, a JSON payload
on stdin, and a decision object whose `permissionDecision: deny` (with a reason) causes the agent
to be re-entered with that reason as the next instruction; a `stop_hook_active` flag prevents
infinite re-entry. To our knowledge this is the first evaluation of gates built on this mechanism.

---

## 3 Problem setting

Throughout, an agent works in a repository and writes plan documents as it goes. We consider the
following artifact-level defects, all of which occur in our own working repository:

| Id | Defect | Mechanically decidable? | Observed in our data |
| --- | --- | --- | --- |
| D-a | Two active plans claim to govern the same topic | yes | yes (5 plans, 4 conflicting) |
| D-b | A retired plan is not marked retired (no supersession pointer) | yes (metadata) | yes (9/9 in the "messy" condition) |
| D-c | A live file references a plan path that no longer exists | yes | yes (18 in a 233-file repo) |
| D-d | A live file references a plan that still *exists* but is obsolete | **no** — requires knowing which plan is authoritative | yes (6 per trajectory in the bare condition) |
| D-e | Two plans contradict each other in content | **no** | yes (four mutually inconsistent plans) |

D-d is the interesting one. It is the defect that actually changes what an agent believes, and it
is invisible to every path-existence check, because the file resolves.

---

## 4 System: a lifecycle gate for plan documents

### 4.1 Invariants

The gate is a single-file, dependency-free Python tool (`planctl`, ≈1.2k LOC, 37 tests). Documents
live in a fixed layout (`docs/plans/<topic>.md`, `docs/plans/tasks/…`, `docs/plans/archive/…`) and
carry a small YAML front-matter (`kind`, `topic`, `status`, `version`, `updated`, `targets`,
`superseded_by`). The checker enforces eight error-level invariants — E1 unique active document
per topic and parseable front-matter, E2 archived documents must carry a supersession pointer, E3
pointers must resolve, E4 supersession chains terminate within 8 hops without cycles, E5 task
plans must reference an existing topic, E6 no live file may reference an archived path, E7 every
`docs/plans/…` reference must resolve, E8 no live file may reference a path the tool itself
relocated — and four warnings (stale open tasks, `git`-detected drift between a topic's declared
targets and its `updated` date, near-duplicate topic names, unresolved intra-document links).
Every finding is reported as `project::path:line`, so the agent can act on it without searching.

### 4.2 Where the gate sits

![Figure 1: Where the gate sits. The runtime emits a Stop event when the agent claims completion; the hook runs the checker on the repository state and either lets the turn end or returns a denial whose reason is the finding list, causing the runtime to re-enter the agent with that reason as the next instruction. The gate is a pure function of repository state — it has no prompt and no model.](fig/fig1-gate.svg)

Three properties distinguish this from a CI check. (i) The gate runs *at the moment the agent
decides it is finished*, so the findings arrive while the agent still has full context. (ii) The
denial carries the findings as the next instruction, so repair is a normal turn rather than a
human follow-up. (iii) It is applied to `SubagentStop` as well, which matters because delegated
work is where artifact discipline is weakest.

One semantic detail matters for anyone replicating this. In the host we instrumented, the `Stop`
event is dispatched *after* the run has already reached `idle`: `AGENT_ENDED → to=idle` is logged
21 ms before the hook process is spawned. The denial path therefore has to deliberately re-open a
finished run. Figure 1 draws the documented contract, not a round trip we measured — no live
denial ever occurred, so the re-entry arrow is the one part of that figure still unverified
(§4.4 item 7, Appendix C).

### 4.3 Three mechanisms that make it deployable

A gate that fires on the first run of a legacy repository gets switched off within a day. We
therefore ship three mechanisms, each of which was forced by a concrete failure:

| Mechanism | Failure it prevents | Behaviour |
| --- | --- | --- |
| **Baseline** | Install on a dirty repo ⇒ hundreds of errors ⇒ gate disabled | First `Stop` only *records* current findings to `.planctl-hook/baseline.json`; pre-existing findings never block |
| **Ratchet** | Baseline becomes a permanent amnesty | Each run rewrites the baseline as `current ∩ baseline`; a fixed defect leaves the amnesty, so *re-breaking it blocks again* |
| **Block budget** | A defect the agent cannot fix locks the session forever | Default 3 denials per session; the 4th stop is allowed and the unresolved items are written to `OPEN.md` for the human |

Two smaller mechanisms are needed for correctness rather than usability: findings are
fingerprinted as `project|code|path|message` with **line numbers stripped** (otherwise every edit
looks like a new problem and the baseline never matches), and the gate writes both
`.codebuddy/settings.json` and `.workbuddy/settings.json` while de-duplicating events within a
5-second window (a runtime that reads both directories would otherwise charge the block budget
twice per stop).

### 4.4 Seven deployment pitfalls, all silent

The engineering contribution we consider most transferable is not the invariants but the list of
ways a gate can be installed, configured, and never run. Each of the following was observed in our
own deployment; each fails *silently* (the configuration looks correct, no error is printed).

1. **Early return on an unexpected layout.** The checker returned "nothing to govern" when the
   root had no `docs/plans`, and the hook returned success on the same condition. Installed,
   configured, permanently inert. Fix: discover governed projects under the root (depth 6,
   skipping hidden and build directories) and check each.
2. **Root-relative reference resolution.** Resolving `docs/plans/x.md` against the workspace root
   in a multi-project workspace produced 29 false "broken reference" findings per run. Fix:
   resolve against the *owning project's* root and namespace findings by project.
3. **Quadratic path resolution.** `relative_to` was called inside the innermost loop (441,333
   calls) for 8.6 s per check — far above any hook timeout that keeps the agent responsive. Fix:
   hoist the computation to the file level and drop redundant `resolve()` calls. Result: 1.9 s.
4. **Shell-dependent command construction.** The installed command used `${VAR:-python}` parameter
   expansion and a relative script path. Under the runtime's actual shell the expansion did not
   happen and the working directory was not guaranteed. Fix: resolve the interpreter and the
   script to absolute paths at install time.
5. **Configuration-directory ambiguity.** The runtime's project-level settings directory differs
   between builds. Writing to "whichever exists" meant never running on the other build. Fix:
   write both.
6. **Self-referential feedback.** Unresolved items were written to `OPEN.md`, which lived inside
   the scanned tree, so each denial added a finding that produced the next denial. Fix: exclude
   the gate's own state directory from scanning.

7. **Installation is not activation.** The host binds hook configuration to a session at
   initialisation, and dispatches the event only on some turn boundaries. In one session holding a
   valid configuration for the whole period, the host logged **six** `Stop` dispatches with
   `stopReason=completed` and spawned the gate **once**. The five misses emitted no warning; the
   only observable signal is the *absence* of the runtime's spawn line. Two consequences follow,
   and they apply to any turn-boundary gate on any host: a gate must assert that it *ran* (a
   heartbeat or a counter), never that it was installed; and "the gate did nothing" is
   indistinguishable from "the gate never ran" unless the gate itself records its invocations.
   Appendix C gives the measurement.

The last item is a property of the runtime rather than of our tool, and it is the most likely
reason a correctly installed gate appears to do nothing.

### 4.5 What the gate deliberately does not do

It does not judge whether two documents contradict each other, does not decide which of several
plans should survive, and does not edit prose. Those decisions are returned to the agent or the
human. The gate is a state machine over documents, not a semantics engine — a restriction we
adopt deliberately (§7) and whose cost we measure in §6.3.

---

## 5 Study design

We report three studies. All task definitions, hidden acceptance suites, and graders were frozen
before the corresponding runs; deviations are recorded in the protocols. No run was discarded.

**S1 — Does gating change what agents produce?** Three pre-registered studies with the same
structure: a task that requires changing code *and* keeping plan/spec artifacts consistent, a
hidden acceptance suite invisible to the agent, and conditions that add (A) nothing, (B) the tool
without enforcement, (C) the tool with a mandated check, (D) prose instruction only, (E) messy
initial state plus enforcement. Studies differ in task family: a synthetic two-case benchmark
(9 runs, 14–18 hidden assertions) [Exp1], two real repositories — `humanize` 4.13.0 and
`python-semver` — with two request phrasings each (8 runs, 12 hidden assertions) [Exp2], and
`humanize` seeded with four mutually contradicting plans plus a misleading `AGENTS.md`, six
conditions × 3 repetitions (18 runs, 14 hidden assertions) [Exp3]. Total: **35 runs**, one model
version, one runtime, Python only.

**S2 — What does a deployed gate actually block?** We replay the gate over the *final* state of
each of the 18 trajectories in Exp3, using the corresponding group snapshot as the install-time
baseline (`experiment4/replay.py`). For each trajectory we compute the fingerprint set before and
after and report two designs: **new-only** (block iff the turn added an error — the deployed
configuration) and **full** (block iff any error exists). This is a counterfactual: we evaluate
the gate's decision function, not the agent's reaction to it.

**S3 — Does the gate find real defects?** A real repository (`Desktop/spec coding`, 233 files,
91 Markdown documents) was migrated to the layout by a scripted transform; the gate was run before
and after [Migration].

Metrics: hidden acceptance pass rate; the number of stale-but-resolvable references treated as
current (D-d), counted by an independent scanner; document-state structure (front-matter present,
archive present, `check` runnable); and for S2 the block decision per variant.

---

## 6 Results

### 6.1 S1: correctness is unchanged; only the state representation moves

| Study | Condition | Correctness (hidden suite) | Stale refs used as current | Machine-checkable state |
| --- | --- | --- | --- | --- |
| Exp1 (9 runs) | A / B / C | 14/14, 14/14, 18/18 — all runs, all conditions | 0 | B partial, C 3/3 |
| Exp2 (8 runs) | A / C | 12/12 all runs | 0 | C only (2/2) |
| Exp3 (18 runs) | A (bare) | **14/14 ×3** | **6 / 6 / 6** | 0/3 |
| | D (prose only) | 14/14 ×3 | 0 / 0 / 0 | 0/3 |
| | B1, B2, C, E | 14/14 ×3 each | 0 | **9/9** |

Three observations.

*The bare baseline is perfect.* In Exp3 the most stripped-down condition — no tool, no
instruction beyond "change the code" — scored 14/14 three times, and one run volunteered an
unprompted note that `AGENTS.md` pointed at a superseded plan without being told to check. The
model reconstructs the authority order from the supersession statements in the documents
themselves. **The task therefore has a ceiling**: the pre-registered decision rule in Exp3 §7 is
"if the bare condition reaches the maximum, the hypothesis is untested, not refuted", and we apply
it. We report a ceiling-limited null, not evidence that gates are useless.

*Prose instruction is sufficient for the *narrative* defect.* The D condition also reached 0 stale
references — but in three different ways across three runs, none of which produced a parseable
status field ("historical" counts 2 / 4 / 6). A human reads these documents correctly; a machine
cannot.

*The only stable difference is the state representation.* 9/9 governed runs are parseable; 0/3 in
both ungoverned conditions are. We note in §7 that this difference is in part definitional: the
tool defines the format it checks. It becomes a finding only if it buys something downstream, and
the two downstream tests we ran — a hand-off test (three fresh agents answered 5 questions from
documents alone, 5/5 in all three conditions) and a CI check — did not show a benefit at this
scale (4 documents). This is the honest boundary of the claim.

### 6.2 S2: the deployed gate blocks nothing; the same gate without a baseline blocks the wrong thing

Counterfactual replay over the 18 trajectories (`experiment4/results/summary4.csv`):

| Group | Runs | Errors before | Errors after | New errors | Blocked (new-only) | Blocked (full) | Active / archived docs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A (bare) | 3 | 4.00 | 4.00 | 0.00 | **0/3** | **3/3** | 4.0 / 0.0 |
| B1 (governed) | 3 | 0.00 | 0.00 | 0.00 | 0/3 | 0/3 | 3.0 / 3.0 |
| B2 (messy → governed) | 3 | 4.00 | 0.00 | 0.00 | 0/3 | 0/3 | 2.0 / 3.0 |
| C (governed + gate) | 3 | 0.00 | 0.00 | 0.00 | 0/3 | 0/3 | 3.0 / 3.0 |
| D (prose only) | 3 | 4.00 | 4.00 | 0.00 | **0/3** | **3/3** | 4.0 / 0.0 |
| E (messy + gate) | 3 | 4.00 | 0.00 | 0.00 | 0/3 | 0/3 | 2.0 / 3.0 |
| **Total** | **18** | | | **0** | **0/18** | **6/18** | |

![Figure 2: Gate decisions for the same 18 trajectories under the two designs. Each cell is one trajectory; groups are marked on the axis. The deployed regression-only design never fires, because no trajectory adds an inconsistency. The same checker without a baseline blocks a third of the trajectories, and every block is the same missing-metadata defect.](fig/fig2-decisions.svg)

![Figure 3: Artifact debt at the start and at the end of each trajectory. Flat red lines are the two conditions that left four pre-existing errors untouched; green lines are the two conditions that retired all four; grey lines started and ended clean. No line slopes upward.](fig/fig3-debt.svg)

The first result is the one we did not anticipate. **No trajectory ever introduced a new
inconsistency.** Agents that were given a tool removed four pre-existing errors (B2, E: 4 → 0);
agents that were not left them in place (A, D: 4 → 4). Under the deployed design — block only on
*new* debt — the gate fired zero times in eighteen trajectories.

The second result follows from the first and is worse than it looks. The same gate without a
baseline blocks 6/18, and all six blocks are the same defect: documents without front-matter. The
two blocked groups are A (bare) and D (prose only) — that is, it blocks the group that wrote
human-readable but unparseable documents, and it does so *regardless of whether the documents are
semantically correct*. D is in fact correct on every semantic metric we measured (0 stale
references, correct hand-off). A gate without a baseline therefore enforces a format, not a
correctness property; a gate with a baseline enforces nothing on this class of failure. Neither is
what the design intended.

Why is there no middle ground in this data? Because the two failure modes are separated in time.
The inconsistency that harms the agent (D-d: a live reference to an obsolete-but-existing plan) is
already present in the starting state; the agent's error is not to *create* it but to *not notice*
it. Any gate whose contract is "do not make it worse" is blind to a error of omission that was
committed before the gate existed.

### 6.3 S3: where the gate does pay — mechanical edits

The migration of the real 233-file repository is the counter-case. There the "turn" is a scripted
transform with a well-defined before/after: 9 documents kept as active topics, 1 superseded, 5
refused relocation because they already live under an archive directory. After the transform the
gate reported **18 errors across 10 files, every one of them a reference that had been silently
invalidated by the move** — 16 pointing at relocated paths (including relative Markdown links that
continue to *look* correct, `[docs/roadmap.md](docs/roadmap.md)`), 2 pointing at archived
documents from the live index. Repairing them took 31 line edits in 11 files plus 4 line-scoped
allowances for audit records that must keep citing the path of the day. Post-repair state: 0
errors, 0 warnings, and 0 new broken links attributable to the migration.

This is the clean case for a turn-boundary gate: the edit is mechanical, the defect is mechanical,
and the "before" state is unambiguous, so both the baseline and the diff are meaningful. It also
supplies the deployability constraint of §4.3 from the other side: our own workspace has **49
pre-existing violations across 29 discovered projects**, and *all 49 are the same defect* — plan
documents that predate the layout and therefore have no parseable status (E1). A gate without a
baseline cannot be installed on such a workspace at all, and a gate whose baseline is never
retired is simply a permanent exemption for the only defect class it can see.

---

## 7 Discussion: the coverage–independence trade-off, measured

Put the pilots and the replay together and a structural picture emerges. Put that picture under
an instrument and part of it moves.

**Coverage is what separates false greens; independence is not.** Six assertion suites judged the
same twenty-four artifacts blind (`experiment7/PROTOCOL7.md`; 144 judgments in
`experiment7/results/REPORT7.md`, which labels them S1–S6): the agent's own tests, those tests plus
a specification-derived appendix, a suite written from the specification alone by a session that
never saw an artifact or a hidden test, one written inside the artifact tree and run to green, a
structural checker, and a smoke suite written by a session that could read the implementation but
was told to assert nothing about values. Twelve artifacts came from the agent under a specification
that asked it to write tests; twelve came from injecting one specification-violating defect into one
of those twelve. Coverage is a mutation kill rate over eight mutants per task. The two suites that
assert only *shape* killed 0.00 and 0.09 of 32 mutants and passed 12 and 10 of the twelve injected
defects. All three of the smoke suite's kills are crashes the mutants introduced by accident — a
rounding change that also dropped a `ROUND_HALF_EVEN` import, surfacing as a `NameError` on a
typical call — not value errors it detected; its behavioural coverage is 0.00. The four behavioural
suites killed 0.91–0.94 and together misjudged three artifacts out of twenty-four: one false green,
two false alarms. Between those two points the axis is not a slope but a cliff. A suite that cannot
see behaviour is not a weaker instrument for the same question; it is an instrument for a different
one.

**Where authorship was actually manipulated, it moved almost nothing.** Paired on identical
artifacts, the agent's own tests and the spec-only suite agreed on 22 of 24: 11 both-pass, 11
both-fail, 2 discordant. The spec-only suite made no error in 24 judgments; the agent's own tests
made two, one false green on an injected defect and one false alarm on a correct artifact. White-box
authorship did not hurt either: the in-tree suite produced no false greens at all and one false
alarm.

**So the coverage axis is the main one, and independence stays as necessary but not sufficient.**
Our pre-registered criterion for H1 required the direction to hold in three of four tasks; only one
task has a contrast at all — on it, the agent's own tests passed 1 of 3 injected defects and the
spec-only suite passed none — and three tie at zero, so H1 is unsupported, for absence of variance
rather than for reversal. H2 does hold, and within the set it was registered for: among the
non-implementer suites, the high-coverage pair produced no false green in 24 negative judgments, the
structural checker 12 in 12, and the direction is the same in all four tasks.

**H3 holds as well, and that is the interesting part.** Its fourth cell — low coverage without
independence — was empty in the first pass and is now filled by the smoke suite: it passed 10 of 12
injected defects, a false-green rate of 0.83, against 0.00 for the high-coverage independent pair
and 0.08 for the high-coverage non-independent pair. The registered criterion (both-high ≤ 10%,
both-low ≥ 50%, gap ≥ 30 pp) is satisfied. But H3 satisfies it only in the sense that low coverage
on its own is fatal. The cell that would show independence carrying weight is the one at 0.08, and
it sits next to 0.00. We therefore take the branch the protocol fixed for this outcome — coverage is
the main driver, the claim weakens to "independence is necessary but not sufficient", and the phrase
"second axis" goes. Two caveats keep it from being a clean win. The low-coverage corner is now two
suites, a structural checker and a smoke suite, and both assert nothing about values, so coverage
and assertion depth remain the same variable, with two examples instead of one. And the spec-only
suite, the in-tree suite, the smoke suite and all twelve artifacts were written by the same model,
so we cannot separate "independence is not load-bearing at this scale" from "a shared prior
cancelled the isolation the design was built on".

**Off-list defects: the cliff extrapolates; the zero does not.** Every negative in the study above
was chosen by an experimenter who had read the specification, so "high coverage and zero false
greens" could be a property of the syllabus rather than of the instrument. The fourth study
(`experiment8/PROTOCOL8.md`, 480 judgments in `experiment8/results/REPORT8.md`) removed the
experimenter: a deterministic random mutator with a frozen operator table enumerates every
single-point mutation of each golden artifact's own source, and a differential probe battery —
written from the specification and belonging to none of the six suites, so that no suite's rate is
defined by the filter — classifies each surviving mutant as behavioural (some observable outcome
changes) or crash-class (dies on import or a typical call). The quotas fill to pool exhaustion:
42 behavioural and 26 crash-class artifacts, each judged blind by the same six suites. All four
pre-registered criteria hold. The cliff extrapolates: on behavioural defects the high-coverage
suites miss 11 of 168 (0.07, CI 0.01–0.14) while S5 and S6 miss 84 of 84 (1.00); no layer
inverts the ranking (H2); the smoke suite kills nothing behavioural and 0.23 of crashes (H3),
confirming that its experiment-seven kills were indeed all cheap; and the sharpness costs almost
nothing in false alarms (0.06, H4). But the zero that anchored the earlier reading does not
extrapolate. Off-list defects lift the high-coverage side from 0.00–0.08 to 0.07–0.14, and the
lift is not uniform: on one task a handful of mutants in corners the specification never pinned —
precision edges the mutator found and the implementer never wrote tests for — fooled *every*
behavioural suite. The registered verdict for the extrapolation hypothesis actually moved with
that handful: at one pool composition it reads 0.14 (criterion fails at the 0.10 line), at another
0.07 (it passes), and the confidence interval straddles the line for a reason. We record the move
in `experiment8/DEVIATIONS8.md` rather than picking the favourable draw. The reading we keep is
therefore: the *shape* of the cliff is robust — instruments that cannot see behaviour are still
worthless, authorship still moves little — but the *altitude* of the high-coverage floor is a
property of how far the specification pins behaviour down. A specification that leaves corners
unpinned is the thing that manufactures false greens, whatever the suite.

**Who pins the specification down?** The off-list result moves the bottleneck from the suite to
the specification, and the obvious next move is to have the agent write a more complete one. That
works for one class of corners and not the other. Call a corner *known-unknown* when the writer
knows to ask about it but has not yet written the answer down: given a convention list — amounts
to cents, UTC timestamps, an empty result is `[]` — an agent records the constraint faithfully
and a spec-derived suite enforces it. Most of the mutants our behavioural suites killed are of
this kind. Call a corner *unknown-unknown* when neither party knows there is a question: in the
2.675 case, whoever writes the requirement may not know that a half-way value in binary floating
point is ambiguous, so no amount of clarification prompting causes the question to be asked.
Structured agent workflows now shipped as plugins — clarification before code, one question at a
time, a written design the human approves, test-first implementation, review between tasks
(exemplified by Superpowers, a skill set rather than a study) — systematise the first class and do
not reach the second. They raise specification completeness from "whatever the model thought of"
to "whatever the human knew to say", which is a genuine improvement with an unchanged ceiling.

**Managing unknown unknowns rather than eliminating them.** We do not claim the second class can
be removed: a property nobody knows to state is not made stateable by a better prompt. Four
practices are available, which we flag as recommendations rather than measurements — none was
manipulated in our studies. (i) Import other people's known unknowns: domain checklists,
postmortem databases and standards convert a corner someone else already hit into a question the
workflow can ask. (ii) Search mechanically: mutation, fuzzing and property-based testing enumerate
departures from a golden artifact without anyone having to anticipate them; experiment 8 is a
small instance, with the corners all suites missed surfaced by a frozen operator table rather than
by insight. (iii) Shrink the surface: every extra option, state or boundary is a place an unstated
assumption can hide, so simplifying the design is a stronger defence than strengthening the
prompt. (iv) Contain the blast radius and feed it back: staged rollout, monitoring, cheap rollback,
and a postmortem-to-specification loop. The `DEVIATIONS8.md` record of the extrapolation verdict
moving with the pool composition is this last practice applied to our own work: a result that did
not survive a regeneration was written down rather than replaced by the favourable draw.

**Why we still pay for it.** The oracle problem is not a statistical claim that survives or fails
with n; it is a statement about who can be wrong together with whom. A self-authored suite that
agrees with an independent one on 22 of 24 artifacts is, in production, indistinguishable from an
independent one — and the case where it disagrees is exactly the case the gate exists for. Our
negative population is also friendlier than production: the 32 mutants were written from the same
specification the suites read, so a spec-derived suite is graded on spec-expressible faults. The
random-mutator study removes the curation but not the source — its 68 mutants are still
mutations of code an implementer wrote to that specification, and real bugs include timing,
environment and requirement misunderstandings that no single-point mutation reaches. We read the
two-judgment gap as a lower bound on the value of independence, not as its measured value.

**The design point is therefore not "more checks" but "invariants that are both decidable and
causally linked to harm" — now for a different reason.** The ranking no longer rests on
independence being scarce; it rests on coverage being expensive. Assertions must reach the
behaviour that can be wrong (the structural suite is what full independence buys when they do not),
and among those that do, prefer the ones a third party can decide. Our data suggests a rough
ranking. Dangling references (D-c) qualify: decidable, and the migration shows 18 of them in one
repository, including forms that human review reliably misses. Duplicate authority (D-a) and
missing lifecycle metadata (D-b) are decidable but only matter if something downstream reads them
— in our hand-off test, nothing did. Resolvable-but-stale references (D-d) and contradictions
(D-e) are the ones that change agent behaviour and the ones no gate can see; they need either an
independent semantic oracle (a different model family, as CASCADE-style cross-validation does) or
a human, and neither can run inside a 30-second hook.

**Implication for gate design: measure progress, not just regressions.** The replay shows that
"no new debt" is satisfied trivially by an agent that does nothing to the artifacts. A gate that
is worth its latency should combine three conditions: no new errors; baseline monotonically
non-increasing (already implemented via the ratchet); and, when the baseline is non-empty, a
*progress obligation* — each session must retire at least one pre-existing finding, or the gate
escalates from a reminder to a block after k turns. We have implemented the first two and specify
the third as a hypothesis for future work rather than a result: our data cannot tell whether
forcing progress improves outcomes, only that the current contract does not create pressure of
any kind.

---

## 8 Threats to validity

**Ceiling.** The decisive threat. A bare agent scored 14/14 three times in Exp3 and 12/12 in
study 2. Under our own pre-registered rule this makes the correctness comparison *untested*
rather than *negative*. Every claim in §6.1 is scoped to "a frontier model, 3–15 file changes,
4 or fewer plan documents".

**Sample size and model coverage.** 18 trajectories at 3 repetitions per condition, one model
version, one runtime, Python only. No significance testing is performed and none should be
inferred from the tables; the quantities we report are exhaustive counts over the recorded runs,
not estimates of a population. The assertion studies behind §7 add 144 and 480 judgments, but
they are not independent observations: six suites judged the same artifacts, and the negatives
are injections rather than natural failures — all twelve real artifacts passed their hidden
acceptance, so the studies measure a suite's detection of specification-expressible faults, not
the false-green rate a deployment would see. The fourth cell of the 2×2 was added after the
first pass showed it empty, which is a design change made with the results in hand; the prompt
that defines that suite was frozen before it produced anything, but the decision to add it was
not. The random-mutator study relaxes one part of this — the negatives are no longer picked one
by one — but not the rest: the operator table was still chosen by a person, so "off-list" means
"not individually curated", never "outside human priors"; the differential probe that classifies
mutants errs toward discarding subtle defects, which biases the high-coverage side conservatively
(i.e. against our conclusion); and the extrapolation verdict moved with the pool's composition
(0.14 → 0.07 across two seeding schemes, recorded as D6 in `experiment8/DEVIATIONS8.md`), so the
0.07 headline should be read with its interval straddling the registered line.

**Counterfactual replay.** S2 evaluates the gate's decision function on recorded final states. It
does not observe what an agent would have done had it been blocked at turn 3, and it inherits any
error in our reconstruction of the install-time baseline (we use the group snapshot, which is
byte-identical to the run's starting state by construction).

**Dispatch reliability.** We never obtained a live denial. In the one session where the
configuration was present for the whole day, the gate ran on 1 of 6 `Stop` dispatches
(Appendix C), and the re-entry step of Figure 1 is therefore contract-level rather than measured.
This bounds what the system claims: the mechanism is enforced only when it actually executes, and
its execution rate on this host is not something we can guarantee. A gate that is advertised as a
control-flow edge must be instrumented as one.

**Self-grading.** The hidden suites, the probes, and the case repositories were authored by the
same person who built the tool. Numeric endpoints are fully scripted (no human judgement), and
reference solutions were validated before the runs, but the choice of what to measure is not
independent. The probe outcomes in Appendix A are therefore best read as existence proofs, not as
estimates of a false-green rate. The assertion study makes this worse in one direction and better
in another: its "independent" suites were written by the same model that wrote the artifacts, so
we test information isolation, not capability heterogeneity, and cannot tell a real null from a
shared prior; but the suites were written before any judgment and their coverage is measured, not
asserted, which the earlier probes could not say.

**Definitional difference.** The "machine-checkable state" column of §6.1 is partly true by
definition: the tool defines the format. We treat it as a precondition for downstream benefit, not
as a benefit, and we found no downstream benefit at the scale tested.

**Unmeasured cost.** We did not measure token consumption, hook latency in the loop beyond the
1.9 s check time, or reviewer time. The block budget (3) was chosen, not tuned.

---

## 9 Conclusion

A `Stop` hook *can* turn "I'm done" into a control-flow edge, on two conditions we had to measure
before trusting either. The edge must actually be traversed — in our deployment the gate executed
on one of six dispatches (Appendix C) — and it is only as sharp as the invariant behind it. In our
data, the class of inconsistency that changes what an agent believes — a live reference to an
obsolete plan that still resolves — is invisible to mechanical checks, and the class that
mechanical checks can decide is not the class agents get wrong. A deployed gate with a baseline
blocked none of 18 recorded trajectories; the same gate without a baseline blocked a third of them,
all for metadata, including a condition whose documents were semantically correct. The usable
design point is narrower than we expected: mechanical invariants over *machine-made* edits (the
18 silent dangling references found in a real 233-file migration), and gates that demand progress
rather than merely forbidding regression.

The assertion layer obeys the same rule one level down. When six suites — from the agent's own
tests to a structural checker with no model and no prompt — judged the same twenty-four artifacts
blind, what separated a trustworthy "passed" from a hollow one was coverage, not authorship: the
two suites that assert only shape killed 0.00 and 0.09 of 32 mutants and passed twelve and ten of
the twelve injected defects, while removing authorship independence from a high-coverage suite
moved two judgments in twenty-four. A random-mutator study (480 judgments) confirmed the shape
off-list and sharpened the sentence: high-coverage suites miss 0.07 of behavioural defects a
mutator finds outside the specification's pinned examples — not zero — and the corners it does
miss are the ones the specification never pinned. A gate that reads "the tests pass" should first
ask what those tests can see; and whoever writes the specification should ask which corners they
left unpinned, because that is where false greens are manufactured. A structured workflow can
surface the corners the writer knows to ask about, but the corners nobody knows to ask about must
be found by mechanical search or absorbed by a postmortem loop — the ceiling moves from the
model's diligence to the specification's completeness, and past that point a better prompt is not
a remedy (§7).

---

## Appendix A — Injected-drift probes

After each agent declared completion, we injected one defect of a fixed type into its own
accepted artifact and re-ran the agent's verification.

| Study | Probe | Injected drift | Rule detector | Agent's own gate | Caught by |
| --- | --- | --- | --- | --- | --- |
| Exp1 | P1 | one doc value reverted | 0 findings | fail | agent-written doc assertion |
| Exp1 | P2 | code constant reverted | 0 findings | fail | agent-written test |
| Exp1 | P3 | mirror table reverted | 0 findings | fail | agent-written consistency test |
| Exp1 | P4 | structural: dangling `depends_on` | **CRITICAL** | pass | rule layer |
| Exp2 | P1 | README example reverted | 0 findings | fail | agent-written assertion |
| Exp2 | P2 | docstring example reverted | 0 findings | **pass** | — (not executed by default test run) |
| Exp2 | P3 | executable `.rst` example reverted | 0 findings | fail | project's own doctest run |
| Exp2 | P4 | `.rst` prose statement falsified | 0 findings | **pass** | — (prose) |

Rule detector: 1/8. Agent's own gate: 5/8. Uncaught: 2/8, both non-executable text.

## Appendix B — Reproduction

| Artifact | Contents |
| --- | --- |
| `planctl/planctl.py` | single-file gate; `hook`, `baseline`, `install-hooks` subcommands; 37 tests |
| `experiment*/protocol*.md` | pre-registered protocols and deviation logs |
| `experiment*/runs/`, `results/` | 35 recorded trajectories and per-run metrics |
| `experiment4/replay.py` | counterfactual replay of the gate over 18 trajectories → `results/summary4.csv` |
| `experiment7/run7.py`, `judge7.py` | 12 Bv runs and 144 blind judgments over 24 artifacts → `results/REPORT7.md` |
| `experiment7/make_s6.py` | regenerates the smoke suite from the prompt, per task |
| `experiment7/mutants.json` | 32 specification-derived mutants (4 tasks × 8) used to measure coverage |
| `experiment8/make_mutants8.py`, `probe_runner.py` | deterministic random mutator (frozen operator table, seed 20261118) and the differential probe battery → `mutants8.json`, 42 behavioural + 26 crash-class artifacts |
| `experiment8/judge8.py`, `collect8.py` | 480 blind judgments over 80 artifacts → `results/REPORT8.md` |
| `migration/real-migration.py` | replayable migration of the 233-file repository |
| `.planctl-hook/baseline.json` | 49 pre-existing findings in the workspace |

Two additional context artifacts are cited but not evaluated: the false-green probes above, and
the hand-off test (three fresh agents, 5 questions, documents only, 5/5 in three conditions).

## Appendix C — How often a `Stop` hook actually runs

Measured on the host that hosted every experiment in this paper (desktop agent host, 2025-10
builds), one session, one valid configuration present on disk from 11:38 onward, log times on a
single day:

| Observation | Count |
| --- | --- |
| Run completions (`AGENT_ENDED`) after installation | 15 |
| `Stop` hook dispatches (`executeStopHooks`, all `stopReason=completed`, `stopHookActive=false`) | 6 |
| Gate processes actually spawned (`HookExecutor spawn … planctl.py hook`) | **1** |

The gap between 6 and 1 is not an error path: `HookManager.getHooks(event)` simply returned an
empty list, the dispatcher returned early, and nothing was logged at warning level. Two structural
facts came out of the same logs. First, the dispatch happens **after** the run reaches `idle`
(`event=AGENT_ENDED … to=idle` at 11:39:57.377, `HookExecutor spawn` at 11:39:57.398), so a denial
must re-open a finished run. Second, the configuration is bound at session initialisation: the
only dispatch that reached the shell was the first one after the settings file appeared, and a
later host restart alone did not restore dispatch for the resumed session.

The practical rule we now follow: the gate writes a heartbeat line on every invocation, and a
deployment is considered live only when the heartbeat appears after a deliberately failing turn.
Absence of blocking is not evidence of a clean repository.

## References (to be completed)

- [SpecKit152] GitHub Spec Kit, Discussion #152 "Evolving specs", 2025.
- [Piskala26] SDD: From Code to Contract, arXiv:2602.00180.
- [Prompt2Process26] From Prompt to Process: a comparison of six SDD frameworks, arXiv:2606.04967.
- [ProReFiCIA25] LLM-Driven Cost-Effective Requirements Change Impact Analysis, arXiv:2511.00262.
- [TraceLLM26] TraceLLM: requirement traceability with prompting, Requirements Engineering, 2026.
- [CASCADE26] CASCADE: cross-validating documentation and code, FSE 2026, arXiv:2604.19400.
- [PRMCI26] Message–code inconsistency in AI-authored pull requests, MSR 2026, arXiv:2601.04886.
- [FeatBench25] FeatBench, arXiv:2509.22237.
- [Reflexion23] Reflexion: language agents with verbal reinforcement learning, NeurIPS 2023.
- [MetaGPT24] MetaGPT, ICLR 2024.
- [ChatDev24] ChatDev, ACL 2024.
- [Weyuker82] E. J. Weyuker, On testing non-testable programs, The Computer Journal, 1982.
- [Barr15] E. T. Barr et al., The oracle problem in software testing: a survey, IEEE TSE, 2015.
- [BohnerArnold96] Bohner & Arnold, Software Change Impact Analysis, IEEE CS Press, 1996.
- [RameshJarke01] Ramesh & Jarke, Toward reference models for requirements traceability, IEEE TSE, 2001.
