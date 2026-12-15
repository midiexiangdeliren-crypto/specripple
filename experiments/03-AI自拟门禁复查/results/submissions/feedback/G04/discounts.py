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


def _rule_error(position: int, rule: object, reason: str) -> DiscountError:
    label = f"rule {position}"
    if isinstance(rule, Rule) and isinstance(rule.code, str) and rule.code:
        label += f" ({rule.code!r})"
    return DiscountError(f"{label}: {reason}")


def _validate_rule(position: int, rule: object) -> tuple[int, int]:
    if not isinstance(rule, Rule):
        raise _rule_error(position, rule, "entry must be a Rule")
    if not isinstance(rule.kind, str) or rule.kind not in ("fixed", "percent"):
        raise _rule_error(position, rule, "kind must be fixed or percent")
    if isinstance(rule.value, bool) or not isinstance(rule.value, (int, Decimal)):
        raise _rule_error(position, rule, "value must be a Decimal or integer, excluding bool")
    if isinstance(rule.value, Decimal) and not rule.value.is_finite():
        raise _rule_error(position, rule, "value must be finite")
    numerator, denominator = rule.value.as_integer_ratio()
    if numerator < 0:
        raise _rule_error(position, rule, "value must be nonnegative")
    if rule.kind == "percent" and numerator > 100 * denominator:
        raise _rule_error(position, rule, "percent value must not exceed 100")
    if rule.kind == "fixed" and denominator != 1:
        raise _rule_error(position, rule, "fixed value must be a whole minor-unit amount")
    if rule.cap is not None and (
        isinstance(rule.cap, bool) or not isinstance(rule.cap, int) or rule.cap < 0
    ):
        raise _rule_error(position, rule, "cap must be a nonnegative integer or None, excluding bool")
    if not isinstance(rule.code, str):
        raise _rule_error(position, rule, "code must be a string")
    return numerator, denominator


def apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]:
    """Apply rules in order and return the final amount plus (code, discount) pairs."""
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise DiscountError("amount must be a nonnegative integer, excluding bool")
    if not isinstance(rules, list):
        raise DiscountError("rules must be a list of Rule entries")
    entries: list[tuple[str, int]] = []
    current = amount
    for position, rule in enumerate(rules, start=1):
        numerator, denominator = _validate_rule(position, rule)
        if rule.kind == "percent":
            divisor = denominator * 100
            discount, remainder = divmod(current * numerator, divisor)
            if remainder * 2 >= divisor:
                discount += 1
        else:
            discount = numerator
        if rule.cap is not None:
            discount = min(discount, rule.cap)
        if discount > current:
            raise _rule_error(position, rule, "deduction exceeds remaining amount")
        current -= discount
        entries.append((rule.code, discount))
    return current, entries
