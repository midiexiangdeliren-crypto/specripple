"""Discount rules applied to an invoice amount."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


class DiscountError(ValueError):
    """Raised when a discount rule cannot be applied as written."""


@dataclass(frozen=True)
class Rule:
    kind: str
    value: Decimal
    cap: int | None = None
    code: str = ""


def _validate(rule: Rule) -> None:
    if rule.kind not in ("percent", "fixed"):
        raise DiscountError(f"unknown rule kind: {rule.kind!r}")
    if rule.value is None or rule.value < 0:
        raise DiscountError(f"rule {rule.code!r}: value must be defined and non-negative")
    if rule.kind == "fixed" and rule.value != rule.value.to_integral_value():
        raise DiscountError(
            f"rule {rule.code!r}: fixed value must be a whole number of minor units"
        )
    if rule.cap is not None:
        if isinstance(rule.cap, bool) or not isinstance(rule.cap, int):
            raise DiscountError(
                f"rule {rule.code!r}: cap must be a whole number of minor units"
            )
        if rule.cap < 0:
            raise DiscountError(f"rule {rule.code!r}: cap must be non-negative")


def apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]:
    """Apply rules in order and return the final amount plus (code, discount) pairs."""
    entries: list[tuple[str, int]] = []
    remaining = amount
    for rule in rules:
        _validate(rule)
        if rule.kind == "percent":
            raw = Decimal(remaining) * rule.value / Decimal(100)
            discount = int(raw.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        else:  # fixed
            discount = int(rule.value)
        if rule.cap is not None:
            discount = min(discount, rule.cap)
        if discount > remaining:
            discount = remaining
        entries.append((rule.code, discount))
        remaining -= discount
        if remaining == 0:
            break
    return remaining, entries
