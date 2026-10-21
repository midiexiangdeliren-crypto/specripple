# specripple

Research repository for agent-lifecycle plan governance. Its current product is `planctl`, a
lifecycle gate for **plan-document consistency** in agentic coding sessions.

Most agent failures we could measure are not wrong code — they are *stale documentation left
behind after correct code*. `planctl` makes "which plan is authoritative" mechanically decidable,
and a `Stop` hook turns the agent's own "I'm done" into a control-flow edge: if the invariant is
violated, the turn is denied and the findings are handed back as the next instruction.

Single file, no dependencies, ~1.4k LOC, 39 tests.

---

## Why

An agent finishes a task, updates the code, and leaves `docs/plans/refund-v2.md` still marked
`status: active` next to a newly written `refund-v3.md`. Nothing breaks at runtime. The next
person — human or agent — reads the wrong plan. In a 233-file migration we ran, this class of
defect appeared **18 times**, and none of them would be caught by a test suite.

The gate does not check code. It checks that the document graph is self-consistent at the moment
the agent claims to be finished.

## What it decides

| Code | Rule |
| --- | --- |
| E1 | every plan has front matter (`kind`/`topic`/`status`/`version`/`updated`); exactly one `active` doc per topic |
| E2 | archived docs declare `superseded_by` + `superseded_at` |
| E3 | `superseded_by` points at a file that exists |
| E4 | the supersede chain is acyclic and terminates at an `active` doc |
| E5 | task plans reference an existing topic |
| E6 | active docs do not cite archived versions |
| E7 | every referenced plan path exists |
| E8 | no reference to a path that a `planctl` move invalidated |

## Quick start

```bash
python planctl/planctl.py init                 # create docs/plans layout
python planctl/planctl.py new-topic refund     # add a topic document
python planctl/planctl.py check                # run the gate by hand
python planctl/planctl.py install-hooks        # wire it to Stop / SubagentStop
```

Installing writes `.codebuddy/settings.json` (and `.workbuddy/settings.json`) with **absolute**
interpreter and script paths, then you must **restart the host application** — hooks are handed
to the agent runtime at session initialisation, so a mid-session install is silently inert.

Verify activation:

```bash
tail -1 .planctl-hook/heartbeat.log   # one line per real invocation
```

## Four safety rails

Installing a gate on a real workspace is the hard part; the checker is easy.

1. **Baseline** — the first run only records. Our own workspace has 49 pre-existing violations
   across 29 discovered projects, so a gate without a baseline cannot be installed at all.
2. **Ratchet** — after each run the baseline becomes `current ∩ known`. Fixing a finding retires
   it; breaking it again counts as new and blocks again.
3. **Budget** — three denials per session, then the turn is allowed and the residue is written to
   `.planctl-hook/OPEN.md` for a human.
4. **Heartbeat** — every invocation appends a line. Without it, "clean repository" and "the gate
   never ran" are indistinguishable in the transcript.

## What the studies found

| Study | Scale | Result |
| --- | --- | --- |
| 1 | 9 runs, self-built substrate, A/B/C | 9/9 perfect, zero difference |
| 2 | 8 runs, real `humanize` + `semver`, two phrasings | 8/8 perfect, zero difference |
| 3 | 18 runs, 6 conditions, 4 contradictory plans | **18/18 all 14/14** |
| Replay | gate decision function replayed over the 18 final states | `new-only` blocks **0/18**; `full` blocks 6/18 (all E1 formatting) |
| Migration | 233 files, 91 markdown | 18 silently broken references, 31 lines repaired |

The headline is a negative result and it is the point of the repository:

> Strong models already resolve contradictory documents on their own (18/18). The capability is
> internalised; the **trigger** and the **canonical form** are not. And because agents under these
> conditions never *introduce* a broken reference — they only fail to retire an old one — a
> "block only on new findings" gate is a no-op for this failure class.

A second, unreported finding: across 15 completed runs after installation the host dispatched the
`Stop` boundary 6 times but spawned the gate process **once**, with no warning. Installation is not
activation. See `paper/` appendix C.

## Layout

```
planctl/          the tool (single file) + 39 tests + design notes
paper/            main.md, 中文摘要, build.py, fig/*.svg, rendered html
experiment/       study 1 report + machine-scored results
experiment2/      study 2 report + results
experiment3/      study 3: protocol, grader, 18 run final states
experiment4/      counterfactual replay of the gate over study 3
migration/        the 233-file migration write-up
spec-coding-migration/  plan documents produced by that migration
PAPER-VIABILITY.md      honest assessment of what is and is not publishable
```

Build the paper: `python paper/build.py` → self-contained `paper/paper.html` (3 inline SVG
figures, prints to PDF directly).

## Known limits

- **No semantics.** A doc claiming "15-minute buckets" beside code doing 60 is invisible to it.
  Of 8 injected drift probes it caught 1; the agent's own self-written assertions caught 5.
- **No new-defect baseline.** On recorded trajectories agents never add broken links, so the
  useful deployment form (new-only) protects against a failure mode they do not exhibit.
- **Dispatch is unreliable.** 6 boundaries → 1 spawn, silently. This is a property of the host,
  not of the tool, and it is why the gate keeps its own heartbeat.

## Status

Research code. The gate works and is installed on this workspace; the paper is a draft. The
missing experiment is a live A/B with real denials — the re-entry path in figure 1 is a contract
we have not yet observed in production.
