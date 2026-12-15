"""Parsing and formatting of monetary amounts in integer minor units."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN
from fractions import Fraction
from typing import Sequence

CURRENCY_EXPONENTS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


class AmountError(ValueError):
    """Raised when an amount cannot be represented in the given currency."""


def exponent_of(currency: str) -> int:
    try:
        return CURRENCY_EXPONENTS[currency]
    except KeyError:
        raise AmountError(f"unknown currency: {currency}") from None


def parse_amount(text: str, currency: str = "USD") -> int:
    """Parse a plain decimal string into integer minor units.

    Over-precise input (more decimal places than the currency's minor unit)
    is rejected with AmountError; no silent rounding is performed.
    """
    exponent = exponent_of(currency)
    if not isinstance(text, str):
        raise AmountError(f"amount must be decimal text, got {type(text).__name__}")
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        raise AmountError(f"not a number: {text!r}") from None
    tp = value.as_tuple()
    decimals = -tp.exponent if tp.exponent < 0 else 0
    if decimals > exponent:
        raise AmountError(
            f"over-precise amount {text!r} for currency {currency}: "
            f"{decimals} decimal places exceeds minor unit exponent {exponent}"
        )
    return int(value.scaleb(exponent))


def format_amount(minor: int, currency: str = "USD") -> str:
    """Format integer minor units as a plain decimal string (no symbol, no grouping)."""
    exponent = exponent_of(currency)
    digits = str(abs(minor)).rjust(exponent + 1, "0")
    body = digits if exponent == 0 else f"{digits[:-exponent]}.{digits[-exponent:]}"
    return f"-{body}" if minor < 0 else body


def allocate(amount: int, weights: Sequence[int | float | Decimal], currency: str = "USD") -> list[int]:
    """Split ``amount`` (minor units) across positive ``weights``.

    Parts are exact minor-unit values that sum exactly to ``amount``;
    leftover minor units are distributed by the largest-remainder rule,
    ties broken by original input order.
    """
    exponent_of(currency)  # validate currency
    weights = list(weights)
    if not weights:
        raise AmountError("weights must not be empty")
    exact_weights = []
    for w in weights:
        if isinstance(w, bool) or not isinstance(w, (int, float, Decimal)):
            raise AmountError(f"invalid weight: {w!r}")
        w = Decimal(str(w))
        if w <= 0:
            raise AmountError(f"weights must be positive, got {w}")
        exact_weights.append(Fraction(w))
    total = sum(exact_weights)
    shares = [Fraction(amount) * w / total for w in exact_weights]
    parts = [s.numerator // s.denominator for s in shares]  # floor
    remainders = [s - p for s, p in zip(shares, parts)]
    leftover = amount - sum(parts)
    # Distribute leftover one each to the largest fractional remainders,
    # ties broken by original input order (stable sort on -remainder).
    order = sorted(range(len(parts)), key=lambda i: (-remainders[i], i))
    for i in order[:leftover]:
        parts[i] += 1
    return parts


def convert(amount: int, rate: int | float | Decimal, from_currency: str, to_currency: str) -> int:
    """Convert ``amount`` (minor units of ``from_currency``) at an explicit rate.

    Returns minor units of ``to_currency``, rounded once half-even to the
    target minor unit. Same-currency conversion is an identity pass-through.
    """
    if isinstance(rate, bool) or not isinstance(rate, (int, float, Decimal)):
        raise AmountError(f"invalid rate: {rate!r}")
    if rate <= 0:
        raise AmountError(f"rate must be positive, got {rate}")
    from_exp = exponent_of(from_currency)
    to_exp = exponent_of(to_currency)
    if from_currency == to_currency:
        return amount
    exact = Fraction(Decimal(str(rate))) * Fraction(amount, 10 ** from_exp) * (10 ** to_exp)
    return _round_half_even(exact)


def _round_half_even(value: Fraction) -> int:
    floor = value.numerator // value.denominator
    frac = value - floor
    if frac > Fraction(1, 2):
        return floor + 1
    if frac < Fraction(1, 2):
        return floor
    return floor if floor % 2 == 0 else floor + 1
