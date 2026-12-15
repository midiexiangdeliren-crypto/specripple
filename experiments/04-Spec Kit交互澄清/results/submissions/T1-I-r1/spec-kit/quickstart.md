# Quickstart: Exact Multi-Currency Money Operations

Prerequisite: Python 3 with the repo's `src/` importable. No setup commands needed beyond the project's existing environment.

## Validate parse rejection and preservation

```python
from decimal import Decimal
from pricing.money import parse_amount, allocate, convert, AmountError

# Rejections (over-precise / non-numeric)
for text, cur in [("1.005", "USD"), ("100.7", "JPY"), ("0.001", "USD"), ("abc", "USD")]:
    try:
        parse_amount(text, cur)
        raise AssertionError(f"expected rejection: {text}/{cur}")
    except AmountError:
        pass

# Preserved behaviour
assert parse_amount("12.34", "USD") == 1234
assert parse_amount("100", "JPY") == 100
assert parse_amount("1.234", "KWD") == 1234
assert parse_amount("1.200", "KWD") == 1200  # trailing zeros are exact
```

## Validate allocation

```python
assert allocate(100, [1, 1, 1]) == [34, 33, 33]
assert allocate(90, [1, 2]) == [30, 60]
assert allocate(1, [1, 1, 1]) == [1, 0, 0]
assert allocate(0, [1, 2]) == [0, 0]
assert allocate(-100, [1, 1, 1]) == [-34, -33, -33]
assert allocate(50, [7]) == [50]

for bad in ([], [1, 0, 1], [1, -2]):
    try:
        allocate(10, bad)
        raise AssertionError(f"expected rejection: {bad}")
    except AmountError:
        pass
```

## Validate conversion

```python
assert convert(1234, 0.5, "USD", "EUR") == 617
assert convert(1001, 0.5, "USD", "EUR") == 500   # 500.5 ties to even
assert convert(100, Decimal("1"), "USD", "USD") == 100

for rate in (0, -0.5):
    try:
        convert(100, rate, "USD", "EUR")
        raise AssertionError("expected rejection")
    except AmountError:
        pass

try:
    convert(100, 0.5, "USD", "XYZ")
    raise AssertionError("expected rejection")
except AmountError:
    pass
```

Expected outcome: all asserts pass; no `AmountError` raised where a value is expected. Full acceptance scenarios are listed in `specs/001-feature/spec.md` (User Stories 1–3 and edge cases); the interface details are in `contracts/money-operations.md`.
