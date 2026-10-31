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


def apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]:
    """Apply rules in order and return the final amount plus (code, discount) pairs."""
    entries: list[tuple[str, int]] = []
    current = amount
    for rule in rules:
        if rule.kind == "percent":
            raw = Decimal(current) * rule.value / Decimal(100)
            discount = int(raw.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        elif rule.kind == "fixed":
            discount = int(rule.value)
        else:
            raise DiscountError(f"unknown rule kind: {rule.kind}")
        discount = min(discount, current)
        current -= discount
        entries.append((rule.code, discount))
    return current, entries
