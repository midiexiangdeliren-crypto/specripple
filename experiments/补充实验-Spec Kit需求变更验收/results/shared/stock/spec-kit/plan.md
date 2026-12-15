# Implementation Plan: Minimum Stock Floors for Batch Reservation

**Branch**: `001-feature` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md` (change spec; historical context in `/previous-spec/`)

## Summary

Extend `reserve_batch` in `app.py` with an optional keyword-only `minimum_stock` parameter: a SKU → floor mapping. The per-request evaluation loop gains one additional check at the same stage as the existing stock-sufficiency check: if accepting the request would leave the SKU's remaining (working) stock below its floor, the request is rejected with the existing `insufficient_stock` outcome. Floors are validated up front (non-negative whole units) before any request is processed. When the option is omitted or a SKU has no floor entry, behaviour is byte-for-byte identical to the current implementation. This is a small additive change to one function — no new modules, data structures, or dependencies.

## Technical Context

**Language/Version**: Python 3 (standard library only; matches `app.py`)

**Primary Dependencies**: None (pure standard library)

**Storage**: N/A — in-memory only, no persistence

**Testing**: pytest via `python -m pytest tests/ -v`; shell-based execution per Windows adapter

**Target Platform**: Local development machine (Windows); single process

**Project Type**: Single-module library function (`app.py`)

**Performance Goals**: Unchanged from previous spec (SC-005): batches of hundreds of requests complete well under a second; the floor check adds one dict lookup per request

**Constraints**: Floors never breached (new SC-006); invalid floors rejected before processing (SC-008); original behaviour preserved when option omitted (SC-009); caller inputs unmodified (existing FR-007, extended to the new mapping by FR-018)

**Scale/Scope**: One function signature extension and one check insertion in `app.py`; supporting docs in `specs/001-feature/`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution file (`.specify/memory/constitution.md`) is an unfilled template with placeholder principles; no concrete, actionable gates are defined. No violations can be evaluated, and none are imposed.

**Post-design re-check**: The design stays minimal — one keyword-only parameter, one up-front validation loop, one comparison inside the existing evaluation loop. No abstractions, persistence, or new status values. PASS.

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output (Stock Floor entity + amended transitions)
├── quickstart.md        # Phase 1 output (validation scenarios for the change)
├── contracts/
│   └── api.md           # Phase 1 output (amended function contract)
└── checklists/
    └── requirements.md  # Existing, from speckit-specify
```

### Source Code (repository root)

```text
app.py                  # reserve_batch() — receives the keyword-only minimum_stock extension
tests/
└── test_reserve_batch.py   # floor-scenario tests added in the tasks/implement phase
```

**Structure Decision**: Unchanged single-project layout; the change touches only `app.py` (plus tests during implementation).

## Complexity Tracking

No constitution violations to justify.
