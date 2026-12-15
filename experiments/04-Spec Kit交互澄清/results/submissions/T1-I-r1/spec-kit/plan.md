# Implementation Plan: Exact Multi-Currency Money Operations

**Branch**: `001-feature` | **Date**: 2026-12-05 | **Spec**: specs/001-feature/spec.md

**Input**: Feature specification from `specs/001-feature/spec.md`

## Summary

Add exact multi-currency support to the pricing library in `src/pricing/money.py`:
1. `parse_amount` rejects over-precise input (e.g. `"1.005"` for USD) with `AmountError` instead of silently rounding; existing valid-input behaviour is unchanged.
2. New `allocate(minor, weights)` splits an amount across positive weights using the largest-remainder rule (ties by earliest input order); negative amounts split the absolute value then negate every part; the total is conserved exactly.
3. New `convert(minor, rate, from_currency, to_currency)` converts at a caller-supplied positive rate, rounds exactly once with round-half-even, and returns target-currency minor units.

Technical approach: integer arithmetic with `Decimal` used only for rate math (exact), `Fraction`-style integer remainder comparisons for allocation — no floats.

## Technical Context

**Language/Version**: Python 3 (stdlib only; matches existing `src/pricing/money.py` which uses `decimal`)
**Primary Dependencies**: none beyond the Python standard library (`decimal`)
**Storage**: N/A
**Testing**: pytest-style tests (validated via quickstart scenarios); the adapter runs test execution
**Target Platform**: any platform running the library (pure Python)
**Project Type**: library
**Performance Goals**: not specified in spec; integer arithmetic is O(n) in number of weights for allocate
**Constraints**: no new public surface on existing functions (FR-012); no rounding option for parsing (FR-001); no float usage for money math
**Scale/Scope**: three operations in one module; no persistence

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution file contains only template placeholders (no ratified principles), so no concrete gates apply. Design self-check:
- Existing public functions (`parse_amount`, `format_amount`, `exponent_of`, `AmountError`) keep signatures and valid-input behaviour — passes FR-002/FR-012.
- All new logic lives in `src/pricing/money.py` — passes FR-012.
- All clarifications resolved in spec; no NEEDS CLARIFICATION remains — passes.

**Status**: PASS (pre- and post-design).

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── money-operations.md   # Public interface contract for the new/changed operations
└── tasks.md             # Phase 2 output ($speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
src/pricing/
└── money.py             # All changes: strict parse_amount, new allocate, new convert
```

**Structure Decision**: Single-module library change; no new packages, no tests directory created by this plan (test execution handled by the adapter against the spec's acceptance scenarios).

## Complexity Tracking

No constitution violations; table intentionally empty.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |
