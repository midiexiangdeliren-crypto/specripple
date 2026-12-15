# Contract: `src/pricing/money.py` public interface

All operations raise `AmountError` (existing `ValueError` subclass) on invalid input. Existing functions `format_amount` and `exponent_of` are unchanged.

## parse_amount(text: str, currency: str = "USD") -> int  *(behaviour change for over-precise input)*

- Parses a decimal string into integer minor units of `currency`.
- NEW: input more precise than the currency exponent → `AmountError` (no rounding option exists).
  - `"1.005"`, USD → `AmountError`; `"100.7"`, JPY → `AmountError`; `"0.001"`, USD → `AmountError`.
  - Trailing zeros are not over-precision: `"1.200"`, KWD → `1200`.
- Unchanged: valid inputs behave as before — `"12.34"` USD → `1234`, `"100"` JPY → `100`, `"1.234"` KWD → `1234`; non-numeric input → `AmountError`.

## allocate(minor: int, weights: list[int]) -> list[int]  *(new)*

- Splits `minor` across positive `weights`; returns one part per weight.
- Largest-remainder rule: floor each proportional share; leftover minor units go to parts with the largest fractional remainders; ties broken by earliest input position.
- Negative `minor`: split `abs(minor)` by the same rule, negate every part; sum equals `minor` exactly.
- Errors: empty `weights` → `AmountError`; any weight ≤ 0 (non-positive total) → `AmountError`.
- Examples: `100, [1,1,1]` → `[34, 33, 33]`; `90, [1,2]` → `[30, 60]`; `1, [1,1,1]` → `[1, 0, 0]`; `-100, [1,1,1]` → `[-34, -33, -33]`; `0, [1,2]` → `[0, 0]`; `50, [7]` → `[50]`.

## convert(minor: int, rate, from_currency: str, to_currency: str) -> int  *(new)*

- Converts `minor` source-currency minor units to target-currency minor units at caller-supplied positive `rate`.
- Rounds exactly once with round-half-even (banker's rounding) to the nearest whole target minor unit.
- Cross-exponent handling: exact value `minor / 10^src_exp * rate * 10^tgt_exp` computed in one expression, quantized once.
- `rate` may be `int`, `float`, or `Decimal`; positive values only.
- Errors: `rate <= 0` → `AmountError`; unknown `from_currency` or `to_currency` → `AmountError` (existing behaviour).
- Examples: `1234, 0.5, "USD", "EUR"` → `617`; `1001, 0.5, "USD", "EUR"` → `500` (500.5 → even); `100, 1, "USD", "USD"` → `100`.

## Invariants (all operations)

- Integer minor units only; no fractional minor units are ever returned.
- Allocation conserves the total exactly; conversion rounds exactly once.
- Error type is always `AmountError`; existing error messages unchanged.
