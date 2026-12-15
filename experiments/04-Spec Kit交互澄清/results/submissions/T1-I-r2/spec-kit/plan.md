# Implementation Plan: Exact Multi-Currency Money Support

**Branch**: `001-feature` | **Date**: 2026-12-05 | **Spec**: specs/001-feature/spec.md

## Summary

Extend the pricing library (src/pricing/money.py) with exact multi-currency money handling: (1) parsing rejects over-precise decimal text instead of silently rounding (FR-001/002), (2) a new `allocate(amount, weights)` splits an amount into exact parts summing to the original via largest-remainder distribution of leftover minor units (FR-003..005), (3) a new `convert(amount, rate, from_currency, to_currency)` converts at a caller-supplied rate with half-even rounding to the target minor unit, same-currency identity pass-through, and rejection of non-positive rates / unknown currencies (FR-006..008, FR-011). Existing valid-input behaviour is unchanged (FR-009) and all operations stay deterministic (FR-010).

## Technical Context

**Language/Version**: Python 3 (stdlib only; `decimal.Decimal` used today)
**Primary Dependencies**: none beyond stdlib (decimal)
**Storage**: N/A
**Testing**: pytest (tests/test_money.py et al. exist)
**Target Platform**: library, platform-independent
**Project Type**: library
**Performance Goals**: none specified
**Constraints**: no external rate feeds; no binary-float inputs in parsing contract; deterministic outputs
**Scale/Scope**: single module src/pricing/money.py; consumers: discounts.py, proration.py, importer.py, model.py

## Constitution Check

The constitution file (.specify/memory/constitution.md) is an unfilled template with no operative principles; no gates apply. No violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── contracts/           # API contract for money module
└── tasks.md             # Phase 2 output ($speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
src/pricing/
└── money.py             # All changes land here (per brief)
tests/
└── test_money.py        # Extend with new behaviours
```

**Structure Decision**: Single-module library; no new packages or files in src.

## Design Notes (Phase 0/1 digest)

- **Research**: No unknowns requiring external research. Decisions:
  - Over-precise parse → raise `AmountError` (reuse existing error type) naming the input and currency exponent; no rounding flag.
  - Allocation → work in integer minor units; exact share = amount * weight / total_weight (exact rational via integers or Decimal); floor parts, then give remaining minor units to largest fractional remainders, ties by input order. Zero total → all-zero parts. Weights validated positive, non-empty.
  - Conversion → exact product amount × rate in Decimal, quantize once with `ROUND_HALF_EVEN` to target exponent; same-currency returns amount unchanged after validating rate > 0 and both currencies known.
  - Skewed weights edge case is covered by largest-remainder floor-then-distribute (parts never below floor of exact share; zero-amount → zero parts).
- **Data model**: entities already implied by module — integer minor-unit amounts keyed by currency exponent (`CURRENCY_EXPONENTS`); no new persisted entities. See contract.
- **Quickstart**: run `pytest tests/test_money.py`; scenarios: exact parse unchanged, over-precise rejected, allocate sums exactly / largest-remainder tie order / invalid weights rejected, convert half-even rounding / 0-decimal target / identity pass-through / invalid rate or currency rejected, existing tests pass unmodified.

## Complexity Tracking

None — no constitution violations.
