# Contract: `src/pricing/proration.py::prorate`

## Signature (unchanged)

```python
def prorate(
    monthly: int,
    start: date,
    end: date,
    period_start: date,
    period_end: date,
) -> int
```

`monthly` is the full period price in minor units; the return value is the prorated charge in minor units (int).

## Semantics

1. Clamp: `billable = [max(start, period_start), min(end, period_end)]`.
2. Billable days (inclusive): `max(0, (billable_end - billable_start).days + 1)`; total period days: `(period_end - period_start).days + 1`.
3. Charge: `round_half_up(monthly × billable_days / period_days)` — exactly one rounding step, result is an `int`.

## Rules

| Input case | Result |
|---|---|
| Interval inside or overlapping the period | proportional charge of covered (clamped) days |
| Interval extends past one or both period boundaries | charge based on clamped overlap only |
| Interval entirely before or after the period | `0` |
| Inverted interval (`start > end`) | `0`, no exception |
| `monthly == 0` | `0` |
| Exact period match | full `monthly`, unchanged |
| Degenerate period (`period_start == period_end`) | 1-day period; charge = `monthly` only if that day is covered |
| `period_start > period_end` | `0` (treated as non-overlapping) |

No exceptions are raised for any date inputs. `ProrationError` is retained for API compatibility but is no longer raised by `prorate`.

## Invariants (testable)

- I1 (SC-003): consecutive disjoint clamped intervals covering the whole period sum exactly to `monthly`.
- I2 (SC-002): no interval ever yields a charge above `monthly`, and out-of-bounds days never contribute.
- I3 (SC-004): results are correct for periods of 28/29/30/31 days, including leap-year February.
