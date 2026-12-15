# Implementation Plan: Activity Event Window Summarization

**Branch**: `001-feature` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md`

## Summary

Implement `summarize(events, start, end)` in the existing `app.py` entry point: accept a batch of raw event rows (tuple `(event_id, user, kind, minute)`) plus an inclusive whole-minute window, and return `{user: {kind: count}}` counting only well-formed, globally de-duplicated events whose minute falls within `[start, end]`. Malformed rows are silently skipped; arrival order never affects the result; empty or fully-filtered input yields an empty summary.

## Technical Context

**Language/Version**: Python 3 (standard library only; no version pin needed — uses no version-specific features beyond 3.8)

**Primary Dependencies**: None (pure standard library; no external packages)

**Storage**: N/A (in-memory, single function call)

**Testing**: pytest (tests will be added in the implementation phase; not authored in this session)

**Target Platform**: Any platform with a Python interpreter; CLI/library use via `app.py`

**Project Type**: Single-module library (`app.py` exposes the public function)

**Performance Goals**: Sub-perceptible latency for batches on the order of thousands of events (single O(n) pass)

**Constraints**: Must not raise on malformed input; must not depend on input ordering; memory O(unique events)

**Scale/Scope**: One public function in `app.py`; tests + docs in `specs/001-feature/`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The project constitution (`.specify/memory/constitution.md`) is an unfilled template with no instantiated principles or gates; therefore no specific gate constraints apply. Procedurally, the plan satisfies the speckit workflow defaults:

- Single-module solution — no unjustified complexity; no violations to track.
- Malformed-input tolerance and determinism are first-class requirements (FR-005..FR-009) and are addressed directly in the design.

**Post-design re-check**: PASS (no gates defined; complexity unchanged).

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file ($speckit-plan command output)
├── research.md          # Phase 0 output ($speckit-plan command)
├── data-model.md        # Phase 1 output ($speckit-plan command)
├── quickstart.md        # Phase 1 output ($speckit-plan command)
├── contracts/           # Phase 1 output ($speckit-plan command)
│   └── summarize.md     # Public API contract of app.summarize
└── tasks.md             # Phase 2 output ($speckit-tasks command - NOT created by $speckit-plan)
```

### Source Code (repository root)

```text
app.py                  # Existing entry point; holds summarize(events, start, end)
tests/
└── test_summarize.py   # Unit tests (created in the implementation phase, not this session)
```

**Structure Decision**: Single existing module `app.py` remains the sole source file; the feature is implemented inside it. No package layout, no new services. `app.py` is NOT modified in this authoring (plan) session; implementation happens in a later `$speckit-implement` step.
