# Data Model: Proration

## Entities

### Billing Period
| Field | Type | Constraints |
|---|---|---|
| period_start | `datetime.date` | defines the reference window start |
| period_end | `datetime.date` | inclusive; ≥ period_start |
| price | `int` | period price in minor units (≥ 0) |

Derived: `period_days = (period_end - period_start).days + 1` (inclusive).

### Requested Interval
| Field | Type | Constraints |
|---|---|---|
| start | `datetime.date` | may lie outside the period |
| end | `datetime.date` | may lie outside the period; may be < start (invalid) |

Derived after clamping: `billable_start = max(start, period_start)`, `billable_end = min(end, period_end)`; `billable_days = max(0, (billable_end - billable_start).days + 1)`.

### Prorated Charge
- `charge = round_half_up(price × billable_days / period_days)` → `int` minor units, one rounding step.
- Zero whenever `billable_days == 0` (non-overlap, inverted interval, or out-of-window) or `price == 0`.

## State Transitions
N/A — pure calculation, no persistent state.

## Validation Rules (from FRs)
- FR-003: no days outside the period are ever billed (clamping).
- FR-004: inclusive day counting on both ends, same rule for interval and period.
- FR-006: period_days comes from actual calendar dates (28–31 days, leap years).
- FR-007: exactly one half-up rounding to whole minor units.
- FR-008: inverted requested interval → zero charge, no exception.
