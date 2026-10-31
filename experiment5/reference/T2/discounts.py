"""Reference solution for T2 (not shipped to agents)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


class DiscountError(ValueError):
    pass


@dataclass(frozen=True)
class Rule:
    kind: str
    value: Decimal
    cap: int | None = None
    code: str = ""


def apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]:
    if amount < 0:
        raise DiscountError("amount must not be negative")

    entries: list[tuple[str, int]] = []
    current = amount
    for rule in rules:
        if current == 0:
            break
        if rule.kind == "percent":
            percent = Decimal(rule.value)
            if not percent.is_finite() or percent < 0 or percent > 100:
                raise DiscountError(f"percentage out of range: {rule.value}")
            raw = Decimal(current) * percent / Decimal(100)
            discount = int(raw.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        elif rule.kind == "fixed":
            fixed = Decimal(rule.value)
            if not fixed.is_finite() or fixed < 0 or fixed != fixed.to_integral_value():
                raise DiscountError(f"invalid fixed discount: {rule.value}")
            discount = int(fixed)
        else:
            raise DiscountError(f"unknown rule kind: {rule.kind}")

        if rule.cap is not None:
            if isinstance(rule.cap, bool) or not isinstance(rule.cap, int) or rule.cap < 0:
                raise DiscountError(f"invalid cap: {rule.cap!r}")
            discount = min(discount, rule.cap)

        discount = min(discount, current)
        current -= discount
        entries.append((rule.code, discount))
    return current, entries
