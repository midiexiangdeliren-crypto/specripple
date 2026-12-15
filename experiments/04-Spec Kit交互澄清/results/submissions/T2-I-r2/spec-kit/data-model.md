# Data Model: Discount Rules with Caps and Strict Application Order

## Entity: Discount Rule (`Rule`)

Frozen dataclass in `src/pricing/discounts.py`.

| Field  | Type           | Constraints                                                                 |
|--------|----------------|-----------------------------------------------------------------------------|
| kind   | `str`          | `"percent"` or `"fixed"`; any other value is rejected                        |
| value  | `Decimal`      | percent: 0–100 inclusive; fixed: positive whole minor unit (e.g. 3.33, not 3.333) |
| cap    | `int \| None`  | maximum discount in minor units; `None` = uncapped; ≥ 0 (negative rejected); 0 valid |
| code   | `str`          | identifier reported in per-rule results                                     |

Validation rules (all enforced with `DiscountError` before any rule is applied):

- percent: `0 <= value <= 100`; a rate above 100 is unappliable
- fixed: `value > 0` and `value == value.quantize(0.01)` (whole minor unit, no rounding applied)
- cap: not negative; a zero cap is well-formed and contributes 0

State: rules are immutable and either apply as written or are rejected; no transitions.

## Entity: Application Result

Return value of `apply_rules`: `tuple[int, list[tuple[str, int]]]`.

- Element 0: final amount in minor units, never negative
- Element 1: ordered `(code, discount)` pairs, one per rule in application order; duplicates appear once per occurrence

## Application state (per invocation)

- `current`: running amount in minor units; starts at `amount` (must be ≥ 0, else `DiscountError`)
- Per rule: `discount = min(raw_discount, cap if defined, current)`; then `current -= discount`
- Percent raw: `Decimal(current) * value / 100`, rounded HALF_UP to whole minor unit before use
- Fixed raw: `value` in minor units, taken exactly
