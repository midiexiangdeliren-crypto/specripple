# Contract: `src/pricing/discounts.py`

## Types

```python
class DiscountError(ValueError): ...

@dataclass(frozen=True)
class Rule:
    kind: str                 # "percent" | "fixed"
    value: Decimal            # percent: 0..100; fixed: positive whole minor unit
    cap: int | None = None    # max discount in minor units; None = uncapped
    code: str = ""
```

## Function

```python
def apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]
```

### Inputs

- `amount`: purchase amount in integer minor units (2 decimal places); must be ≥ 0
- `rules`: rules applied strictly in list order; each occurrence of a duplicate is applied

### Returns

- `(final_amount, [(code, discount), ...])`
- `final_amount`: int minor units, never negative
- per-rule pairs in application order; each `discount` is the applied amount in minor units (cap-bound and remaining-amount-bound; percentage discounts rounded half up to whole minor units before use)

### Errors

Raises `DiscountError` (operation fails as a whole, no partial application) when:

- `amount < 0`
- unknown `rule.kind`
- percent rule with `value < 0` or `value > 100`
- fixed rule with `value <= 0` or value not a whole minor unit (e.g. `3.333`)
- `cap < 0`

A cap of 0 is valid and contributes a reported discount of 0.

### Guarantees

- Strict supplied-order application; each rule acts on the amount remaining after prior rules
- Every discount is bounded by the rule's cap (if any) and the remaining amount
- Deterministic; no silent skipping
