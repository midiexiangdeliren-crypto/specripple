# Implementation Plan: Correct Proration for Partial Billing Periods

**Branch**: `001-feature` | **Date**: 2026-12-05 | **Spec**: specs/001-feature/spec.md

**Input**: Feature specification from `/specs/001-feature/spec.md`

## Summary

Correct `src/pricing/proration.py::prorate` so a partial billing period is charged proportionally by calendar days. The requested interval is clamped to the billing period (inclusive day counting at both ends), the charge is `period_price × billable_days / period_days`, and rounding is applied exactly once, half-up, to a whole minor unit. Non-overlapping and invalid (start > end) intervals return a zero charge.

## Technical Context

**Language/Version**: Python 3 (standard library only; `datetime`, `decimal`)
**Primary Dependencies**: none beyond stdlib (existing `src/pricing/money.py` uses integer minor units, `ROUND_HALF_UP`)
**Storage**: N/A
**Testing**: pytest
**Target Platform**: library module used by the pricing package
**Project Type**: library
**Performance Goals**: N/A (pure date arithmetic)
**Constraints**: single rounding step; no sub-day granularity; one period at a time (caller iterates periods)
**Scale/Scope**: one function (`prorate`) in `src/pricing/proration.py`

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The project constitution (`.specify/memory/constitution.md`) is an unfilled template with no actionable principles or gates. No gate violations are assessable; plan proceeds.

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── contracts/proration.md  # Phase 1 output (function contract)
└── quickstart.md        # Phase 1 output
```

### Source Code (repository root)

```text
src/pricing/
├── proration.py         # prorate() — the only code changed
└── money.py             # existing minor-unit convention referenced (no change)

tests/
└── (unit tests for prorate() — added in tasks/implementation phase)
```

**Structure Decision**: Existing single-package layout (`src/pricing`) is reused; no new modules. Current `prorate()` is wrong (half-open `[start, end)` day counting, no clamping, raises on out-of-range inputs implicitly); it will be corrected per the contract, without changing its signature.
