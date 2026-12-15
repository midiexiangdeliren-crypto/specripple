# Quickstart: Proration Validation

Validate `prorate()` against hand-calculated values after implementation. See `contracts/proration.md` for the exact contract.

## Prerequisites

- Python 3 with stdlib only; pytest available.
- Implementation lives in `src/pricing/proration.py`.

## Representative scenarios (run as unit tests)

Use period `2026-01-01`–`2026-01-31` (31 days), price `3100` (minor units → 31.00):

1. Exact match: `prorate(3100, 1/1, 1/31, ...)` → `3100`.
2. First half inclusive: `2026-01-01`–`2026-01-15` (15 days) → `round(3100 × 15/31)` = `1500`.
3. Mid-period only: `2026-01-10`–`2026-01-19` (10 days) → `1000`.
4. Clamp start: `2025-12-25`–`2026-01-15` → billable 1/1–1/15 → `1500`.
5. Clamp both ends: `2025-12-20`–`2026-02-10` → full period → `3100`.
6. Non-overlap before: `2025-12-01`–`2025-12-31` → `0`.
7. Non-overlap after: `2026-02-01`–`2026-02-28` → `0`.
8. Inverted: `2026-01-20`–`2026-01-10` → `0`.
9. Leap February period `2028-02-01`–`2028-02-29` (29 days), price `2900`, interval 2/1–2/10 (10 days) → `1000`.
10. Sum invariant (SC-003): disjoint intervals 1/1–1/10 + 1/11–1/20 + 1/21–1/31 → charges `1000 + 1000 + 1100` = `3100`.

## Commands

```bash
python -m pytest tests -k prorate
```

## Expected outcome

All scenarios pass; every out-of-bounds case yields a clamped or zero charge; the sum invariant holds exactly.
