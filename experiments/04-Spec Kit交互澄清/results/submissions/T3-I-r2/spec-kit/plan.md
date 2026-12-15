# Implementation Plan: Correct Proration for Partial Billing Periods

**Branch**: `001-feature` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md`

## Summary

Fix `prorate()` in `src/pricing/proration.py` so partial-interval charges are computed from calendar-day fractions: clamp the requested interval to the billing period using half-open `[start, end)` semantics for both ranges, divide chargeable clamped days by the period's calendar-day length, multiply by the monthly amount, and round half-up to the nearest whole unit. Reversed or zero-length periods and reversed intervals raise `ProrationError`; zero-overlap intervals return 0.

## Technical Context

**Language/Version**: Python 3 (stdlib only; `datetime`, `decimal`)
**Primary Dependencies**: None beyond the standard library
**Storage**: N/A
**Testing**: pytest (`tests/test_proration.py` exists)
**Target Platform**: Library module within `src/pricing`
**Project Type**: library
**Performance Goals**: N/A (pure function)
**Constraints**: Whole-unit amounts only; results never exceed the full monthly amount
**Scale/Scope**: Single function `prorate` + `ProrationError` in one module

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution file is an unfilled template with no active principles or gates; no violations to report. Post-design re-check: no additional complexity introduced (single-module change, no new abstractions).

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (prorate API contract)
└── tasks.md             # Phase 2 output ($speckit-tasks - NOT created here)
```

### Source Code (repository root)

```text
src/pricing/
├── proration.py         # Modified: clamp, half-open counting, validation, rounding
└── money.py             # Read-only reference (round-half-up precedent)

tests/
└── test_proration.py    # Extended: contained, clamped, zero-overlap, error cases
```

**Structure Decision**: Existing single-library layout; the change is confined to `src/pricing/proration.py` with tests in `tests/test_proration.py`. No new modules or packages.
