# Quickstart: Validate Discount Rules with Caps and Strict Application Order

## Prerequisites

- Python 3 with the repo on `sys.path` (tests run from repo root)
- pytest

## Run

```bash
python -m pytest tests/test_discounts.py -v
```

## Validation scenarios

Each scenario asserts `apply_rules(amount, rules)` from `src/pricing/discounts.py` (amounts in minor units; 100.00 → 10000).

1. **Single capped rule** (US1.1): amount 10000, one percent rule value 20, cap 1000 → final 9000, discount 1000 (cap-bound, not 2000).
2. **Single rule below cap** (US1.2): amount 10000, percent 20, cap 5000 → final 8000, discount 2000.
3. **Uncapped rule** (US1.3): percent rule with cap `None` applies and reports the full raw discount.
4. **Strict order** (US2.1): amount 10000, A (percent 10, cap 500) then B (percent 10, no cap) → discounts 500, 950; final 8550.
5. **Order sensitivity** (US2.2/SC-003): same rules reversed → different discounts, matching strict-order hand computation.
6. **Empty rules** (US2.3): `apply_rules(10000, [])` → `(10000, [])`.
7. **Rounding** (edge case): a fractional percentage discount is rounded half up to a whole minor unit at application time; the rounded value feeds later rules.
8. **Bounds** (edge cases): discount exceeding remaining amount is bounded; cap equal to raw discount applies in full; zero cap reports 0; final amount never negative.
9. **Rejections** (US3/SC-002): each of negative amount, negative percent rate, rate > 100, non-positive fixed amount, non-minor-unit fixed amount (e.g. `Decimal("3.333")`), negative cap, unknown kind raises `DiscountError`; no partial application.

## Expected outcome

All scenarios pass; every hand-computed value matches exactly.
