# Contract: `src.pricing.prorate` Public API

Library contract for the proration module. This is the interface callers depend on; signatures and error behavior are fixed by the spec.

## `ProrationError(ValueError)`

Raised with a descriptive message for:
- Reversed billing period (`period_end < period_start`) — FR-006
- Zero-length billing period (`period_end == period_start`) — FR-009
- Reversed requested interval (`end < start`) — FR-007

## `prorate(monthly: int, start: date, end: date, period_start: date, period_end: date) -> int`

### Inputs
| Parameter | Type | Meaning |
|-----------|------|---------|
| `monthly` | `int` | Whole-unit amount covering one full billing period |
| `start`, `end` | `date` | Requested interval, half-open `[start, end)` |
| `period_start`, `period_end` | `date` | Billing period, half-open `[period_start, period_end)` |

### Returns
- Prorated charge: `round_half_up(monthly × chargeable_days ÷ total_days)`, where `chargeable_days` is the day count of the interval clamped to the period, and `total_days` is the period's half-open day count.
- `0` when the interval does not overlap the period, including boundary-touching cases (`end == period_start`, `start == period_end`) and zero-length intervals inside the period — never an error (FR-008).
- Never exceeds `monthly` (FR-004).

### Errors
- Raises `ProrationError` (no amount returned) for the three invalid-input cases listed above (FR-006, FR-007, FR-009).

### Behavioral examples
| Period | Interval | monthly | Result |
|--------|----------|---------|--------|
| Jan 1 – Jan 31 (30d) | Jan 5 – Jan 15 (10d) | 300 | 100 |
| Jan 1 – Jan 31 | Feb 1 – Mar 1 (no overlap) | 300 | 0 |
| Jan 1 – Jan 31 | Jan 31 – Feb 5 (touches end) | 300 | 0 |
| Jan 1 – Jan 31 | Dec 20 – Feb 1 (encloses) | 300 | 300 |
| Jan 1 – Jan 31 | Jan 15 – Jan 1 (reversed) | 300 | ProrationError |
| Jan 15 – Jan 1 (reversed period) | any | 300 | ProrationError |
| Jan 1 – Jan 1 (zero-length period) | any | 300 | ProrationError |
