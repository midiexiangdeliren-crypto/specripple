# Implementation Plan: Kind-Filtered Event Summarization

**Branch**: `001-feature` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md` (change on top of `previous-spec/`)

## Summary

Extend the existing `summarize(events, start, end)` in `app.py` with an optional keyword-only `kinds` parameter. `None`/omitted preserves the established behavior exactly; a non-empty collection restricts counting to events whose `kind` is a member of `kinds`; an empty collection yields `{}`. When provided, kind filtering happens before dedup so an unselected-kind occurrence of an event ID cannot suppress a selected-kind occurrence of the same ID. Window bounds and all other established behavior are untouched.

## Technical Context

**Language/Version**: Python 3 (standard library only; matches existing `app.py`)

**Primary Dependencies**: None (pure standard library)

**Storage**: N/A (in-memory, single function call)

**Testing**: pytest (tests will be added in the implementation phase; not authored in this session)

**Target Platform**: Any platform with a Python interpreter; library use via `app.py`

**Project Type**: Single-module library (`app.py` exposes the public function)

**Performance Goals**: Sub-perceptible latency for batches on the order of thousands of events (SC-105); membership testing against `kinds` should be O(1), i.e. a set

**Constraints**: Must not raise on malformed input; must not change any established behavior when `kinds` is omitted; filter-before-dedup ordering is mandatory

**Scale/Scope**: One parameter added to one public function in `app.py`; docs in `specs/001-feature/`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The project constitution (`.specify/memory/constitution.md`) is an unfilled template with no instantiated principles or gates; no specific gate constraints apply. Procedurally:

- Single-module change to an existing function — no unjustified complexity; no violations to track.
- Backward compatibility (FR-102) and filter-before-dedup ordering (FR-104) are first-class requirements addressed directly in the design.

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
│   └── summarize.md     # Updated public API contract of app.summarize
└── tasks.md             # Phase 2 output ($speckit-tasks command - NOT created by $speckit-plan)
```

### Source Code (repository root)

```text
app.py                  # Existing entry point; holds summarize(events, start, end, *, kinds=None)
tests/
└── test_summarize.py   # Unit tests (extended in the implementation phase, not this session)
```

**Structure Decision**: Single existing module `app.py` remains the sole source file; the change is a parameter addition plus a per-row filter inside `summarize`. No package layout, no new services. `app.py` is NOT modified in this authoring (plan) session; implementation happens in a later `$speckit-implement` step.
