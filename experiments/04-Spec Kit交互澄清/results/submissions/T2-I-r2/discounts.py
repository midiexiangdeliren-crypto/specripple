"""Discount rules applied to an invoice amount."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

_MINOR_UNIT = Decimal(1)


class DiscountError(ValueError):
    """Raised when a discount rule cannot be applied as written."""


@dataclass(frozen=True)
class Rule:
    kind: str
    value: Decimal
    cap: int | None = None
    code: str = ""


def _is_whole_minor_unit(value: Decimal) -> bool:
    return value == value.to_integral_value()


def _validate(amount: int, rules: list[Rule]) -> None:
    if amount < 0:
        raise DiscountError(f"negative starting amount: {amount}")
    for position, rule in enumerate(rules):
        ident = f"rule at position {position} (code={rule.code!r})"
        if rule.kind == "percent":
            if rule.value < 0 or rule.value > 100:
                raise DiscountError(
                    f"{ident}: percent value {rule.value} outside allowed range 0..100"
                )
        elif rule.kind == "fixed":
            if rule.value <= 0:
                raise DiscountError(f"{ident}: fixed value {rule.value} must be positive")
            if not _is_whole_minor_unit(rule.value):
                raise DiscountError(
                    f"{ident}: fixed value {rule.value} is not a whole minor unit"
                )
        else:
            raise DiscountError(f"{ident}: unknown rule kind: {rule.kind}")
        if rule.cap is not None and rule.cap < 0:
            raise DiscountError(f"{ident}: negative cap: {rule.cap}")


def apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]:
    """Apply rules in order and return the final amount plus (code, discount) pairs."""
    _validate(amount, rules)
    entries: list[tuple[str, int]] = []
    current = amount
    for rule in rules:
        if rule.kind == "percent":
            raw = Decimal(current) * rule.value / Decimal(100)
            discount = int(raw.quantize(_MINOR_UNIT, rounding=ROUND_HALF_UP))
        else:  # fixed, validated above
            discount = int(rule.value)
        if rule.cap is not None:
            discount = min(discount, rule.cap)
        discount = min(discount, current)
        current -= discount
        entries.append((rule.code, discount))
    return current, entries
