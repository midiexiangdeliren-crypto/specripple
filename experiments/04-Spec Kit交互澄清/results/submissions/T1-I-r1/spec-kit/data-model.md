# Data Model: Exact Multi-Currency Money Operations

## Entities

### Amount

Monetary value as an integer number of minor units plus a currency.

- Field: `minor: int` — integer minor units (may be negative for credits)
- Field: `currency: str` — ISO-style code, one of `CURRENCY_EXPONENTS` keys
- Validation: currency must be known (`exponent_of` raises `AmountError` on unknown codes); parse input must be numeric and exactly representable in the currency's exponent.

### Currency

- Field: `code: str`; Field: `exponent: int` — decimal places of the minor unit (USD/EUR: 2, JPY: 0, KWD: 3). Defined in `CURRENCY_EXPONENTS`; unchanged by this feature.

### Weight set

- Ordered list of positive weights `[w_1..w_n]`. Absolute scale irrelevant, only proportions. Validation: non-empty, every `w_i > 0` (equivalently total > 0, no negatives). Invalid → `AmountError`.

### Rate

- Caller-supplied positive multiplier for conversion. Must be strictly `> 0`; `0` or negative → `AmountError`. Carried as `Decimal` for exact math.

## State transitions

None (pure functions; no persisted state).

## Operations and invariants

### parse_amount(text, currency) -> int

- Invariant: result == exact minor-unit value of input; over-precise input (any digit beyond the currency exponent, including values like `"0.001"` for USD) rejected with `AmountError`; trailing zeros allowed (`"1.200"` KWD → 1200); non-numeric input → `AmountError` (unchanged).
- Normalisation: `Decimal.normalize()` drops trailing zeros before comparing precision, so `"1.200"` is accepted for KWD but `"1.005"` is rejected for USD.

### allocate(minor, weights) -> list[int]

- Invariants: `sum(parts) == minor`; every part is an integer; sign(parts) follows sign(minor) on magnitude split; leftover distribution per largest fractional remainder with earliest-index tie break.
- Errors: empty weights, any `w_i <= 0` → `AmountError`.
- Examples: `allocate(100, [1,1,1])` → `[34, 33, 33]`; `allocate(90, [1,2])` → `[30, 60]`; `allocate(-100, [1,1,1])` → `[-34, -33, -33]`; `allocate(1, [1,1,1])` → `[1, 0, 0]`; `allocate(0, ...)` → all zeros.

### convert(minor, rate, from_currency, to_currency) -> int

- Invariant: exactly one rounding, `ROUND_HALF_EVEN`, to the target currency's minor unit; result expressed in target minor units.
- Errors: rate ≤ 0 → `AmountError`; unknown currency → `AmountError` (existing behaviour).
- Examples: `convert(1234, 0.5, "USD", "EUR")` → `617`; `convert(1001, 0.5, "USD", "EUR")` → `500` (500.5 ties to even); `convert(100, Decimal("1"), "USD", "USD")` → `100`.
- Cross-exponent: `source_minor / 10^src_exp * rate * 10^tgt_exp` evaluated as a single exact Decimal expression before the single quantize.
