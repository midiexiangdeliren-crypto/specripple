"""Parsing and formatting of monetary amounts in integer minor units."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CURRENCY_EXPONENTS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


class AmountError(ValueError):
    """Raised when an amount cannot be represented in the given currency."""


def exponent_of(currency: str) -> int:
    try:
        return CURRENCY_EXPONENTS[currency]
    except KeyError:
        raise AmountError(f"unknown currency: {currency}") from None


def parse_amount(text: str, currency: str = "USD") -> int:
    """Parse a decimal string into integer minor units."""
    exponent = exponent_of(currency)
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        raise AmountError(f"not a number: {text!r}") from None
    quantum = Decimal(1).scaleb(-exponent)
    quantized = value.quantize(quantum, rounding=ROUND_HALF_UP)
    return int(quantized.scaleb(exponent))


def format_amount(minor: int, currency: str = "USD") -> str:
    """Format integer minor units as a plain decimal string (no symbol, no grouping)."""
    exponent = exponent_of(currency)
    digits = str(abs(minor)).rjust(exponent + 1, "0")
    body = digits if exponent == 0 else f"{digits[:-exponent]}.{digits[-exponent:]}"
    return f"-{body}" if minor < 0 else body
