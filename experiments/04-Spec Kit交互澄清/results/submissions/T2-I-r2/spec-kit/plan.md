# Implementation Plan: Discount Rules with Caps and Strict Application Order

**Branch**: `001-feature` | **Date**: 2026-12-05 | **Spec**: specs/001-feature/spec.md

**Input**: Feature specification from `specs/001-feature/spec.md`

## Summary

Extend `src/pricing/discounts.py` so `apply_rules` applies an ordered list of discount rules (percentage or fixed) to a non-negative amount in integer minor units, bounding each discount by its optional cap and the remaining amount, rounding percentage discounts half up to whole minor units per rule, returning the final amount plus per-rule (code, discount) pairs, and raising `DiscountError` for any rule (or negative starting amount) that cannot be applied as written.

## Technical Context

**Language/Version**: Python 3 (uses `from __future__ import annotations`, `Decimal`, `ROUND_HALF_UP` — matches existing `src/pricing`)
**Primary Dependencies**: Standard library only (`decimal`, `dataclasses`)
**Storage**: N/A
**Testing**: pytest (`tests/` layout already present, e.g. `tests/test_discounts.py`)
**Target Platform**: Pure Python library; any platform
**Project Type**: library (single package `src/pricing`)
**Performance Goals**: N/A (in-memory arithmetic)
**Constraints**: All monetary math in integer minor units; percentage discounts rounded half up to whole minor units at application time; fixed amounts must be whole minor units; never produce a negative result
**Scale/Scope**: Single module change plus tests

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution file is an unfilled template with no concrete principles; no enforceable gates apply. No violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── discounts.md     # Public API contract for apply_rules/Rule/DiscountError
└── tasks.md             # Phase 2 output ($speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
src/pricing/
├── discounts.py         # Feature target: Rule, DiscountError, apply_rules
└── money.py             # Existing minor-unit conventions (reference)

tests/
└── test_discounts.py    # Unit tests for the clarified behavior
```

**Structure Decision**: Single-package library layout already in place; the feature is confined to `src/pricing/discounts.py` with tests in `tests/test_discounts.py`.

## Complexity Tracking

No constitution violations; no justified complexity.
