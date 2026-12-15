# Implementation Plan: In-Memory Stock Reservation

**Branch**: `001-feature` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md`

## Summary

Implement `reserve_batch(stock, requests, existing=None)` in Python: a single-threaded, in-memory batch reservation operation. Requests are processed first-come-first-served in submission order; each succeeds only if the SKU has sufficient remaining stock, otherwise it is rejected without partial reservation. Request identifiers already present in the reservation map (successfully handled) are reported as already-handled without reserving again. The function returns updated remaining stock, the full reservation set, and one outcome per input request in input order, and never mutates caller-owned inputs.

## Technical Context

**Language/Version**: Python 3 (standard library only; matches `app.py`)

**Primary Dependencies**: None (pure standard library)

**Storage**: N/A — in-memory only, no persistence

**Testing**: pytest (or plain `unittest`/asserts run via `python -m pytest`); shell-based execution per Windows adapter

**Target Platform**: Local development machine (Windows); single process

**Project Type**: Single-module library function (`app.py`)

**Performance Goals**: Batch of hundreds of requests across dozens of SKUs completes well under a second (SC-005)

**Constraints**: No overselling (stock never negative, FR-003); idempotent retries by request identifier (FR-005); caller inputs must remain unmodified (FR-007); outcomes in input order (FR-009)

**Scale/Scope**: One function in `app.py`; small data model (stock map, reservation map, outcome list)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution file (`.specify/memory/constitution.md`) is an unfilled template with placeholder principles; no concrete, actionable gates are defined. No violations can be evaluated, and none are imposed.

- I. (placeholder) — no gate
- II. (placeholder) — no gate
- III. Test-first (template placeholder) — treated as guidance: quickstart.md and contracts define testable validation scenarios for the tasks/implement phase
- IV–V. (placeholders) — no gate

**Post-design re-check**: Design stays minimal (one pure function, no abstractions, no persistence) — consistent with the simplicity intent of the template. PASS.

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── api.md           # Phase 1 output (function contract)
└── checklists/
    └── requirements.md  # (existing, from speckit-checklist)
```

### Source Code (repository root)

```text
app.py                  # reserve_batch() implementation lives here (unchanged by this planning session)
tests/
└── test_reserve_batch.py   # unit/behavior tests (created in tasks/implement phase)
```

**Structure Decision**: Single-project layout. The feature is one pure function already stubbed in `app.py`; tests sit in a `tests/` directory at the repository root. No packages, services, or frameworks are introduced.

## Complexity Tracking

No constitution violations to justify.
