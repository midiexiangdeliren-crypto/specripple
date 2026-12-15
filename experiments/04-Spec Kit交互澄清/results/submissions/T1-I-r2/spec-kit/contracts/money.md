# Contract: src/pricing/money.py public API

All functions raise `AmountError` (existing `ValueError` subclass) on invalid input. Operations are deterministic and side-effect free. Amounts are integers in minor units; currencies are ISO-style codes resolved via `CURRENCY_EXPONENTS`.

## Existing (unchanged for valid inputs)

### `exponent_of(currency: str) -> int`
- Returns the minor-unit exponent for a known currency; raises `AmountError("unknown currency: ...")` otherwise.

### `parse_amount(text: str, currency: str = "USD") -> int`
- Parses plain decimal text into integer minor units.
- **Changed (FR-002)**: input with more decimal places than the currency exponent is rejected with `AmountError` identifying the over-precision; no rounding is performed and no rounding parameter exists. Examples: `"12.34"` USD → `1234`; `"12.345"` USD → `AmountError`; `"1234"` JPY (0 decimals) → `1234`.
- Malformed/non-numeric text → `AmountError` (existing behaviour).
- Binary float input is outside the contract (undefined; no tolerance).

### `format_amount(minor: int, currency: str = "USD") -> str`
- Unchanged.

## New

### `allocate(amount: int, weights: Sequence[int|float|Decimal], currency: str = "USD") -> list[int]`
- Splits `amount` (minor units) across `weights` proportionally; returns parts in minor units, same currency.
- Guarantee: `sum(parts) == amount` exactly (FR-004).
- Rule: exact share_i = amount × weight_i / Σweights, computed exactly; each part is floor(exact share); leftover minor units assigned one each to the parts with the largest fractional remainders, ties broken by original input order (largest-remainder, FR-004).
- Validity (FR-005): raises `AmountError` on empty weights, any weight ≤ 0, non-numeric weights, or negative `amount` combined with... (no special case — negative amounts follow the same rules).
- `amount == 0` → all parts 0.
- Example: 100 minor units, weights [1,1,2] → [25, 25, 50]. 1 minor unit, weights [1,1,1] → [1, 0, 0] (first part wins the tie by input order).

### `convert(amount: int, rate: int|float|Decimal, from_currency: str, to_currency: str) -> int`
- Returns the converted amount in minor units of `to_currency`.
- Validation (FR-008, FR-011): `rate` must be > 0 (else `AmountError`); both currencies must be known (else `AmountError`).
- Same-currency call (from == to): identity pass-through — returns `amount` unchanged; rate still validated but not applied.
- Otherwise: exact value = amount × rate (computed in exact Decimal / rational arithmetic), then rounded **once** to the nearest whole target minor unit with exact .5 ties to the even neighbour (`ROUND_HALF_EVEN`, FR-007).
- Works for 0-, 2-, 3-decimal target currencies (FR-007 / SC-004).
- Example: 1000 (10.00 USD) at rate 0.9 to EUR → 900 (9.00 EUR). 1 (0.01 USD) at rate 0.5 → 0.005 EUR → rounds half-even to 0.
