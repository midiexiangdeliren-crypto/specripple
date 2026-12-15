"""Exact parsing, formatting, allocation, and conversion of integer minor units."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal, InvalidOperation, localcontext

CURRENCY_EXPONENTS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


class AmountError(ValueError):
    """Raised when an amount cannot be represented in the given currency."""


def exponent_of(currency: str) -> int:
    if not isinstance(currency, str):
        raise AmountError("currency must be a supported code")
    try:
        return CURRENCY_EXPONENTS[currency]
    except KeyError:
        raise AmountError(f"unknown currency: {currency}") from None


def _decimal_ratio(value: str | Decimal | int) -> tuple[int, int]:
    try:
        with localcontext() as context:
            context.traps[InvalidOperation] = True
            decimal_value = Decimal(value.strip() if isinstance(value, str) else value)
    except InvalidOperation:
        raise AmountError("not a valid decimal") from None
    if not decimal_value.is_finite():
        raise AmountError("decimal must be finite")
    return decimal_value.as_integer_ratio()


def parse_amount(text: str, currency: str = "USD") -> int:
    """Parse an exactly representable decimal string into integer minor units."""
    exponent = exponent_of(currency)
    numerator, denominator = _decimal_ratio(text.strip())
    minor, remainder = divmod(numerator * 10**exponent, denominator)
    if remainder:
        raise AmountError("amount requires rounding in this currency")
    return minor


def format_amount(minor: int, currency: str = "USD") -> str:
    """Format integer minor units as a plain decimal string (no symbol, no grouping)."""
    exponent = exponent_of(currency)
    digits = str(abs(minor)).rjust(exponent + 1, "0")
    body = digits if exponent == 0 else f"{digits[:-exponent]}.{digits[-exponent:]}"
    return f"-{body}" if minor < 0 else body


def allocate(amount: int, weights: Sequence[int]) -> list[int]:
    """Split signed minor units by integer weights using stable largest remainders."""
    if not isinstance(amount, int) or isinstance(amount, bool):
        raise AmountError("amount must be an integer minor-unit count")
    if not isinstance(weights, Sequence) or isinstance(weights, (str, bytes, bytearray)):
        raise AmountError("weights must be an ordered sequence of integers")
    snapshot = tuple(weights)
    if not snapshot or any(
        not isinstance(weight, int) or isinstance(weight, bool) or weight < 0
        for weight in snapshot
    ):
        raise AmountError("weights must be nonempty nonnegative integers")
    total = sum(snapshot)
    if not total:
        raise AmountError("weights must have a positive sum")
    entitlements = [divmod(abs(amount) * weight, total) for weight in snapshot]
    shares = [quotient for quotient, remainder in entitlements]
    remaining = abs(amount) - sum(shares)
    ranked = sorted(range(len(snapshot)), key=lambda index: (-entitlements[index][1], index))
    for index in ranked[:remaining]:
        shares[index] += 1
    return [-share for share in shares] if amount < 0 else shares


def convert(
    amount: int, rate: str | Decimal | int, from_currency: str, to_currency: str
) -> int:
    """Convert minor units at destination-major/source-major rate; round ties away."""
    source_scale = 10**exponent_of(from_currency)
    target_scale = 10**exponent_of(to_currency)
    if not isinstance(amount, int) or isinstance(amount, bool):
        raise AmountError("amount must be an integer minor-unit count")
    if isinstance(rate, bool) or not isinstance(rate, (str, Decimal, int)):
        raise AmountError("rate must be exact decimal text, Decimal, or integer")
    numerator, denominator = _decimal_ratio(rate)
    if numerator <= 0:
        raise AmountError("rate must be strictly positive")
    quotient, remainder = divmod(abs(amount) * numerator * target_scale, denominator * source_scale)
    if remainder * 2 >= denominator * source_scale:
        quotient += 1
    return -quotient if amount < 0 else quotient
