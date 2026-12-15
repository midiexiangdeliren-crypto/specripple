# Quickstart: Validating Proration

Prerequisites: Python 3 with `pytest`. No other setup; the feature is a pure function in `src/pricing/proration.py`.

## Run the test suite

```bash
python -m pytest tests/test_proration.py -v
```

Expected: all tests pass, covering contained intervals, full-period intervals, overhang clamping, enclosing intervals, zero-overlap/boundary-touch zero charges, and the three `ProrationError` cases.

## Manual checks (REPL)

```python
from datetime import date
from src.pricing.proration import prorate, ProrationError

# P1: contained interval — 10 of 30 days of a 300 monthly amount
prorate(300, date(2026, 1, 5), date(2026, 1, 15),
        date(2026, 1, 1), date(2026, 1, 31))      # -> 100

# P2: clamp — interval encloses the period, charge is full amount
prorate(300, date(2025, 12, 20), date(2026, 2, 1),
        date(2026, 1, 1), date(2026, 1, 31))      # -> 300

# Edge: boundary-touching (half-open) -> zero charge, no error
prorate(300, date(2026, 1, 31), date(2026, 2, 5),
        date(2026, 1, 1), date(2026, 1, 31))      # -> 0

# P3: errors
prorate(300, date(2026, 1, 15), date(2026, 1, 1),
        date(2026, 1, 1), date(2026, 1, 31))      # ProrationError (reversed interval)
prorate(300, date(2026, 1, 1), date(2026, 1, 31),
        date(2026, 1, 1), date(2026, 1, 1))       # ProrationError (zero-length period)
```

Expected outcomes per the contract: see `contracts/prorate-api.md`; field definitions: `data-model.md`.
