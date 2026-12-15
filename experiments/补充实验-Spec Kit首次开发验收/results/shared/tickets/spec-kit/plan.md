# Implementation Plan: Ticket Queue Cursor Pagination

**Branch**: `001-feature` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md`

## Summary

Implement `list_tickets(tickets, limit, after=None, status=None)` in `app.py` (function signature already fixed; app.py currently raises NotImplementedError). The queue is ordered by priority descending, then creation minute ascending, then ticket ID ascending (final deterministic tie-break). Pagination uses an opaque cursor encoding the sort-key tuple of the last ticket of the previous page, so resume is position-based (deleted-ticket safe). Optional single-status filter applies before ordering/pagination. Malformed cursors raise `ValueError`.

## Technical Context

**Language/Version**: Python 3 (stdlib only; compatible with 3.8+)

**Primary Dependencies**: None (standard library only)

**Storage**: N/A — in-memory list of rows supplied by the caller

**Testing**: pytest

**Target Platform**: Any Python runtime (pure function, no I/O)

**Project Type**: library module (single-file `app.py`) + tests

**Performance Goals**: O(n log n) sort per request; no full re-sort required per page beyond the initial ordering of the supplied rows

**Constraints**: Pure function; must not mutate caller's list; deterministic across runs (sort keys fully specified, no reliance on input order)

**Scale/Scope**: In-memory datasets of arbitrary size; single function + tests

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution file is the unmodified template (no concrete principles defined). Checked against generic gate expectations:

| Gate | Status |
|------|--------|
| Simplicity (single module, no extra abstractions) | PASS |
| Test-first support (pure function, easily testable) | PASS |
| No unjustified complexity | PASS |

No violations. Complexity Tracking section is empty.

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── list_tickets.md  # Function contract (signature, cursor format, errors)
└── tasks.md             # Phase 2 output ($speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
app.py                 # list_tickets implementation (existing signature, unchanged file path)
tests/
└── test_list_tickets.py
```

**Structure Decision**: Single existing module `app.py` holds the implementation; tests live under `tests/`. No new packages, no framework.

## Complexity Tracking

> Empty — no constitution violations to justify.
