# Contract: `src/pricing/discounts.py` Public API

Feature: Discount Rules with Per-Rule Caps and Strict Application Order (spec 001-feature)

## `Rule` (frozen dataclass)

```python
@dataclass(frozen=True)
class Rule:
    kind: str            # "percent" | "fixed"
    value: Decimal       # percent number (percent) or whole minor units (fixed)
    cap: int | None      # optional max contribution, whole minor units
    code: str            # identifier reported in the breakdown
```

### Validity ("applicable as written")

A rule is applicable exactly as written only when all of the following hold. Any violation is a rejection condition (FR-007/FR-008):

- `kind` is `"percent"` or `"fixed"` (any other value: rejected).
- `value` is defined and non-negative.
  - `percent`: a non-negative number; it may exceed 100 (over-discounting is handled by cap/remaining limits, not rejection).
  - `fixed`: a non-negative whole number of minor units.
- `cap`, when not `None`, is a non-negative whole number of minor units (`int`; `bool` not accepted). A cap of `0` is valid and applicable: the rule runs, contributes 0, and appears in the breakdown with 0. It is NOT a rejection.

## `DiscountError(ValueError)`

Raised when any supplied rule cannot be applied as written. When raised, no priced result is produced (FR-008). Rejection is checked rule-by-rule as each rule is reached, in application order.

## `apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]`

Applies `rules` in the exact supplied order (no reorder, dedup, or filtering — FR-006) to `amount` (whole minor units).

### Algorithm (per rule, in order)

1. Validate the rule (see Validity); raise `DiscountError` on violation.
2. Initial calculation:
   - `percent`: `raw = Decimal(remaining) * value / 100`, then round half-up to a whole minor unit (FR-012).
   - `fixed`: `discount = int(value)` (already whole minor units).
3. Cap: `discount = min(discount, cap)` if `cap is not None` (cap applied after rounding, FR-003/FR-011).
4. Remaining limit: if `discount > remaining`, set `discount = remaining`.
5. Record `(rule.code, discount)` in the breakdown; subtract from `remaining`.
6. If `remaining == 0`, stop immediately: later rules are neither evaluated nor reported (clarification 2026-12-05). This is NOT a rejection.

### Return value

- `final_amount`: whole minor units, never negative (FR-009; structurally guaranteed by step 4).
- breakdown: one `(code, contribution)` pair per applied rule, in application order; a capped rule reports its capped contribution (FR-011); a zero-cap rule reports `0`.

### Examples

| amount | rules | result |
|---|---|---|
| 10000 | `percent 15%` | `(8500, [("P15", 1500)])` |
| 10033 | `percent 15%` | `(8528, [("P15", 1505)])` (1504.95 → half-up 1505) |
| 10000 | `percent 50%`, cap 3000 | `(7000, [("HALF", 3000)])` |
| 10000 | `percent 50%`, cap 0 | `(10000, [("HALF", 0)])` |
| 10000 | `fixed 2500, uncapped` ×2 codes A,B | `(5000, [("A", 2500), ("B", 2500)])` |
| 300 | `fixed 200` then `fixed 200` | `(0, [("A", 200), ("B", 100)])` — remaining limit; final floored at 0 |
| 300 | `fixed 200` then rules reaching remaining 0 | later rules omitted after remaining hits 0 |
| 500 | `[]` | `(500, [])` |
| 500 | `kind="percent", value=-10` | `DiscountError` (no result) |
| 500 | `cap=-1` | `DiscountError` |

### Guarantees

- Deterministic: identical inputs always produce identical outputs (SC-003).
- Every non-rejected invocation returns a final amount with a breakdown (SC-001/SC-005); the breakdown is empty only for an empty rule set.
- Same rule set in different orders yields order-specific results (each rule evaluated against the post-previous-rules remaining amount, FR-005).
