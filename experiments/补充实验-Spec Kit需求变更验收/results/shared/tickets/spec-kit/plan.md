# Implementation Plan: Newest-First Ordering Option for Ticket Queue

**Branch**: `001-feature` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md`

## Summary

Extend `list_tickets(tickets, limit, after=None, status=None)` in `app.py` with a keyword-only `newest_first=False` parameter (signature stays backward compatible; the flag cannot be passed positionally). When true, the sort key becomes `(-priority, -created_minute, ticket_id)` — priority still descending, creation minute newest first, ticket ID tie-break still ascending. Cursors gain an ordering marker: encode `"nf": true/false` in the cursor payload; decode treats a missing `"nf"` as `false`, so every pre-change cursor remains valid for default-ordering requests (FR-009). Keyset resume compares against the sort key of the *requested* ordering, which keeps resume position-based and deleted-ticket safe in both orderings (FR-007). A decoded ordering that disagrees with the request's flag raises `ValueError` (FR-008). Default ordering, error behavior, and existing cursor behavior are otherwise untouched.

## Technical Context

**Language/Version**: Python 3 (stdlib only; compatible with 3.8+)

**Primary Dependencies**: None (standard library only)

**Storage**: N/A — in-memory list of rows supplied by the caller

**Testing**: pytest

**Target Platform**: Any Python runtime (pure function, no I/O)

**Project Type**: library module (single-file `app.py`) + tests

**Performance Goals**: O(n log n) sort per request, same as before; no additional passes beyond the existing filter/sort/paginate pipeline

**Constraints**: Pure function; must not mutate caller's list; deterministic across runs; fully backward compatible (default ordering + pre-change cursors byte-identical behavior)

**Scale/Scope**: In-memory datasets of arbitrary size; one function signature extension + cursor payload extension + tests

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution file is the unmodified template (no concrete principles defined). Checked against generic gate expectations:

| Gate | Status |
|------|--------|
| Simplicity (one new parameter, one sort-key variant, one cursor field — no new modules/abstractions) | PASS |
| Test-first support (pure function, easily testable) | PASS |
| No unjustified complexity (cursor ordering marker is required by FR-005/FR-008/FR-009) | PASS |

No violations. Complexity Tracking section is empty. Re-checked after Phase 1 design: the data model and contract add only the `nf` cursor field and the ordering-conditional sort key — still no structural complexity. PASS.

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── list_tickets.md  # Updated function contract (new flag, cursor marker, errors)
├── checklists/
│   └── requirements.md  # Spec quality checklist ($speckit-specify output)
└── tasks.md             # Phase 2 output ($speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
app.py                 # list_tickets + helpers (existing file, extended in place)
tests/
└── test_list_tickets.py
```

**Structure Decision**: Single existing module `app.py` holds the implementation; tests live under `tests/`. No new packages, no framework — same shape as the previous feature.

## Complexity Tracking

> Empty — no constitution violations to justify.
