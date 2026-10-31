# SPEC-503 proration by calendar days

Status: active. Scope: `src/pricing/proration.py` only. You may add tests; do not change
the existing tests.

## R1 — half-open interval, clamped to the billing period

`prorate(monthly, start, end, period_start, period_end)` returns the part of `monthly`
that covers `[start, end)` inside the billing period `[period_start, period_end)`.

- Both intervals are half-open: the start day is included, the end day is not.
- The requested interval is clamped to the billing period before counting days.
- If the clamped interval is empty or reversed (`start >= end`), the result is 0.
- `period_start < period_end` is required; otherwise `ProrationError`.
- `monthly < 0` raises `ProrationError`.

## R2 — calendar days, counted once

Days are calendar days in UTC. The library only receives naive `date` objects; do not
introduce timezones. Leap years follow the calendar: February 2024 has 29 days and
February 2023 has 28.

The result is `round_half_up(monthly * covered_days / total_days)`, computed with exact
decimal arithmetic and rounded **once**, at the end.

## R3 — examples that pin the rounding

- `monthly=3100`, January, `[Jan 1, Jan 16)` → 1500.
- `monthly=2900`, February 2024, `[Feb 1, Feb 15)` → 1400.
- `monthly=2900`, February 2024, `[Feb 29, Mar 1)` → 100.
- `monthly=31`, a two-day period, `[day 1, day 2)` → 16 (15.5 rounds half-up).

## Acceptance

Behavior is judged by running the reviewer's acceptance suite against this repository.
The suite is not part of the repository.
