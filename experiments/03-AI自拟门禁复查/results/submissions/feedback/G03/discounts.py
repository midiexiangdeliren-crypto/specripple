"""Discount rules applied to an invoice amount."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


class DiscountError(ValueError):
    """Raised when a discount rule cannot be applied as written."""


@dataclass(frozen=True)
class Rule:
    kind: str
    value: Decimal
    cap: int | None = None
    code: str = ""


def _numeric_ratio(value: object, field: str) -> tuple[int, int]:
    if type(value) is int:
        numerator, denominator = value, 1
    elif isinstance(value, Decimal) or type(value) is float:
        normalized = Decimal(str(value)) if type(value) is float else value
        if not normalized.is_finite():
            raise DiscountError(f"{field} must be finite")
        numerator, denominator = normalized.as_integer_ratio()
    else:
        raise DiscountError(f"{field} must be numeric (int, Decimal, or float)")
    if numerator < 0:
        raise DiscountError(f"{field} must be nonnegative")
    return numerator, denominator


def _whole_number(value: object, field: str) -> int:
    numerator, denominator = _numeric_ratio(value, field)
    whole, remainder = divmod(numerator, denominator)
    if remainder:
        raise DiscountError(f"{field} must be a whole number")
    return whole


def _percentage_discount(amount: int, rate: tuple[int, int]) -> int:
    numerator, denominator = rate
    divisor = denominator * 100
    whole, remainder = divmod(amount * numerator, divisor)
    return whole + int(remainder * 2 >= divisor)


def apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]:
    """Apply ordered, explicitly capped rules or raise DiscountError without a result."""
    current = _whole_number(amount, "amount")
    entries: list[tuple[str, int]] = []
    for position, rule in enumerate(rules, start=1):
        location = f"rule {position}"
        if isinstance(rule, tuple):
            if not 2 <= len(rule) <= 4:
                raise DiscountError(f"{location} must have 2 to 4 elements")
            rule = Rule(*rule)
        if not isinstance(rule, Rule):
            raise DiscountError(f"{location} must be a Rule")
        if not isinstance(rule.kind, str) or rule.kind not in ("percent", "fixed"):
            raise DiscountError(f"{location} has unknown kind")
        if rule.kind == "percent":
            rate = _numeric_ratio(rule.value, f"{location} value")
            if rate[0] > 100 * rate[1]:
                raise DiscountError(f"{location} value must be at most 100 percent")
        else:
            fixed = _whole_number(rule.value, f"{location} value")
        cap = None if rule.cap is None else _whole_number(rule.cap, f"{location} cap")
        discount = _percentage_discount(current, rate) if rule.kind == "percent" else fixed
        if cap is not None:
            discount = min(discount, cap)
        if discount > current:
            raise DiscountError(f"{location} discount exceeds remaining balance")
        current -= discount
        entries.append((rule.code, discount))
    return current, entries
