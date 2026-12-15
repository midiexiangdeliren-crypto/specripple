# Data Model: Correct Proration for Partial Billing Periods

## Entities

### Billing Period
- **Fields**: `period_start: date`, `period_end: date`
- **Derived**: `total_days = (period_end - period_start).days` — the proration denominator
- **Validation**: `period_end > period_start` required (reversed → error FR-006; equal → error FR-009); no state transitions

### Requested Interval
- **Fields**: `start: date`, `end: date`
- **Derived**: clamped to `[max(start, period_start), min(end, period_end))`; `chargeable_days = (clamp_end - clamp_start).days` when positive, else 0
- **Validation**: `end >= start` required (reversed → error FR-007); zero-length (`end == start`) is valid and yields 0 chargeable days

### Monthly Amount
- **Fields**: `monthly: int` — whole units covering one full period
- **Derived**: `prorated = round_half_up(monthly × chargeable_days ÷ total_days)`, always ≤ `monthly`

## Relationships

- The Requested Interval is clamped against the Billing Period; only the intersection is charged.
- The Monthly Amount scales by the ratio `chargeable_days : total_days`.

## Invariants

- `0 <= chargeable_days <= total_days` (follows from clamping; implies FR-004 cap).
- `0 <= prorated <= monthly`.
- Errors are raised before any arithmetic; no amount is produced for invalid input (SC-003).
