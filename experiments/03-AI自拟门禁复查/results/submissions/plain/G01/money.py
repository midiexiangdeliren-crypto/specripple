"""Exact parsing, allocation, conversion and formatting in integer minor units."""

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


def _require_integer(value: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise AmountError("amounts and weights must be integers, not booleans")


def _decimal_ratio(value: str | Decimal | int) -> tuple[int, int]:
    try:
        with localcontext() as context:
            context.traps[InvalidOperation] = True
            decimal_value = Decimal(value.strip()) if isinstance(value, str) else Decimal(value)
    except (InvalidOperation, ValueError, TypeError):
        raise AmountError("not an exact decimal") from None
    if not decimal_value.is_finite():
        raise AmountError("decimal must be finite")
    return decimal_value.as_integer_ratio()


def parse_amount(text: str, currency: str = "USD") -> int:
    """Parse finite decimal text exactly, rejecting nonzero excess precision."""
    exponent = exponent_of(currency)
    if not isinstance(text, str):
        raise AmountError("amount must be decimal text")
    numerator, denominator = _decimal_ratio(text)
    minor, remainder = divmod(numerator * 10 ** exponent, denominator)
    if remainder:
        raise AmountError("amount is not representable in this currency")
    return minor


def format_amount(minor: int, currency: str = "USD") -> str:
    """Format integer minor units as a plain decimal string (no symbol, no grouping)."""
    exponent = exponent_of(currency)
    digits = str(abs(minor)).rjust(exponent + 1, "0")
    body = digits if exponent == 0 else f"{digits[:-exponent]}.{digits[-exponent:]}"
    return f"-{body}" if minor < 0 else body


def allocate(amount: int, weights: Sequence[int]) -> list[int]:
    """Split minor units by largest remainders, breaking ties by input order."""
    _require_integer(amount)
    if not isinstance(weights, Sequence) or isinstance(weights, (str, bytes, bytearray)):
        raise AmountError("weights must be an ordered sequence")
    snapshot = list(weights)
    for weight in snapshot:
        _require_integer(weight)
        if weight < 0:
            raise AmountError("weights must be nonnegative")
    total_weight = sum(snapshot)
    if not snapshot or total_weight == 0:
        raise AmountError("weights must have a positive sum")
    portions = [divmod(abs(amount) * weight, total_weight) for weight in snapshot]
    shares = [portion[0] for portion in portions]
    leftover = abs(amount) - sum(shares)
    ranking = sorted(range(len(snapshot)), key=lambda index: (-portions[index][1], index))
    for index in ranking[:leftover]:
        shares[index] += 1
    return [-share for share in shares] if amount < 0 else shares


def convert(
    amount: int,
    rate: str | Decimal | int,
    from_currency: str,
    to_currency: str,
) -> int:
    """Convert using target major units per source major unit; round halves away."""
    _require_integer(amount)
    source_exponent = exponent_of(from_currency)
    target_exponent = exponent_of(to_currency)
    if isinstance(rate, bool) or not isinstance(rate, (str, Decimal, int)):
        raise AmountError("rate must be exact decimal text, Decimal or integer")
    rate_numerator, rate_denominator = _decimal_ratio(rate)
    if rate_numerator <= 0:
        raise AmountError("rate must be positive")
    numerator = abs(amount) * rate_numerator * 10 ** target_exponent
    denominator = rate_denominator * 10 ** source_exponent
    result, remainder = divmod(numerator, denominator)
    if 2 * remainder >= denominator:
        result += 1
    return -result if amount < 0 else result
