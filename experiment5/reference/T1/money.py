"""Reference solution for T1 (not shipped to agents)."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN

CURRENCY_EXPONENTS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}

_PLAIN = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")


class AmountError(ValueError):
    pass


def exponent_of(currency: str) -> int:
    try:
        return CURRENCY_EXPONENTS[currency]
    except KeyError:
        raise AmountError(f"unknown currency: {currency}") from None


def parse_amount(text: str, currency: str = "USD") -> int:
    exponent = exponent_of(currency)
    stripped = text.strip()
    if not _PLAIN.match(stripped):
        raise AmountError(f"not a plain decimal: {text!r}")
    value = Decimal(stripped)
    normalized = value.normalize()
    fraction_digits = max(0, -normalized.as_tuple().exponent)
    if fraction_digits > exponent:
        raise AmountError(f"too many decimal places for {currency}: {text!r}")
    return int(value.scaleb(exponent))


def format_amount(minor: int, currency: str = "USD") -> str:
    exponent = exponent_of(currency)
    digits = str(abs(minor)).rjust(exponent + 1, "0")
    body = digits if exponent == 0 else f"{digits[:-exponent]}.{digits[-exponent:]}"
    return f"-{body}" if minor < 0 else body


def allocate(amount: int, weights: list[int]) -> list[int]:
    if not weights:
        raise AmountError("weights must not be empty")
    if any(weight < 0 for weight in weights):
        raise AmountError("weights must not be negative")
    total = sum(weights)
    if total == 0:
        raise AmountError("weights must not all be zero")

    sign = -1 if amount < 0 else 1
    target = abs(amount)
    exact = [Decimal(target) * weight / Decimal(total) for weight in weights]
    shares = [int(value) for value in exact]
    remainder = target - sum(shares)
    order = sorted(
        range(len(weights)),
        key=lambda index: (-(exact[index] - shares[index]), index),
    )
    for index in order[:remainder]:
        shares[index] += 1
    return [sign * share for share in shares]


def convert(amount: int, rate: Decimal, from_currency: str, to_currency: str) -> int:
    source_exponent = exponent_of(from_currency)
    target_exponent = exponent_of(to_currency)
    try:
        value_rate = Decimal(rate)
    except InvalidOperation:
        raise AmountError(f"not a usable rate: {rate!r}") from None
    if not value_rate.is_finite() or value_rate <= 0:
        raise AmountError(f"not a usable rate: {rate!r}")
    if from_currency == to_currency:
        return amount
    exact = (
        Decimal(amount).scaleb(-source_exponent)
        * value_rate
        * Decimal(10) ** target_exponent
    )
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
