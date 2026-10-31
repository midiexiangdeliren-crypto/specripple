# SPEC-501 exact amounts, allocation and conversion

Status: active. Scope: `src/pricing/money.py` only. You may add tests; do not change the
existing tests. `format_amount` keeps its current contract (no symbol, no grouping).

## R1 — precision is exact, never silently rounded

`parse_amount(text, currency)` must reject text whose fractional part has more digits than
the currency exponent. `AmountError` is raised; the message is not graded.

- USD/EUR: 2 decimals. `1.005` and `1.2300` differ: the first is an error, the second is 123.
- KWD: 3 decimals; `1.2345` is an error.
- JPY: 0 decimals; `1.0` is allowed (a trailing zero), `1.5` is an error.
- Only plain decimal text is accepted: optional sign, digits, optional decimal point and
  digits, with at least one digit. Exponent notation such as `1e2` is an `AmountError`,
  as are empty strings and non-numeric text.
- Unknown currencies remain an `AmountError`.

## R2 — allocate by largest remainder

Add `allocate(amount: int, weights: list[int]) -> list[int]`.

- The result has the same length as `weights` and sums exactly to `amount`.
- Shares are proportional to the weights. Start from the floor of each exact share, then
  hand out the remaining units, one per index, to the largest fractional parts. Ties go to
  the **earlier index**.
- `amount == 0` returns a list of zeros.
- Negative amounts are handled by allocating `abs(amount)` and negating every share; the
  result still sums to `amount`.
- An empty weight list, a negative weight, or weights that are all zero raise `AmountError`.

## R3 — convert with half-even rounding

Add `convert(amount: int, rate: Decimal, from_currency: str, to_currency: str) -> int`.

- `amount` is in minor units of `from_currency`; the result is in minor units of
  `to_currency`.
- The exact value is `amount / 10**exp(from) * rate * 10**exp(to)` and is rounded **once**,
  to the nearest integer, with ties to even (banker's rounding).
- Converting to the same currency returns `amount` unchanged, without consulting the rate.
  (The rate must still be a usable number; see the next clause.)
- A rate that is zero, negative, or NaN raises `AmountError`; unknown currencies raise
  `AmountError`.

## Acceptance

Behavior is judged by running the reviewer's acceptance suite against this repository.
The suite is not part of the repository.
