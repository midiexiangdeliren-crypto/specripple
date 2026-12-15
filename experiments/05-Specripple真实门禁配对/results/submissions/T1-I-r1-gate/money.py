"""Parsing and formatting of monetary amounts in integer minor units."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext

CURRENCY_EXPONENTS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


class AmountError(ValueError):
    """Raised when an amount cannot be represented in the given currency."""


def exponent_of(currency: str) -> int:
    try:
        return CURRENCY_EXPONENTS[currency]
    except KeyError:
        raise AmountError(f"unknown currency: {currency}") from None


def parse_amount(text: str, currency: str = "USD") -> int:
    """Parse a decimal string into integer minor units.

    Rejects input more precise than the currency's minor-unit exponent
    (no silent rounding); trailing zeros are not over-precision.
    """
    exponent = exponent_of(currency)
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        raise AmountError(f"not a number: {text!r}") from None
    if not value.is_finite():
        raise AmountError(f"not a number: {text!r}")
    normalized = value.normalize()
    if normalized.as_tuple().exponent < -exponent:
        raise AmountError(
            f"amount {text!r} has more precision than {currency} supports"
        )
    return int(normalized.scaleb(exponent))


def format_amount(minor: int, currency: str = "USD") -> str:
    """Format integer minor units as a plain decimal string (no symbol, no grouping)."""
    exponent = exponent_of(currency)
    digits = str(abs(minor)).rjust(exponent + 1, "0")
    body = digits if exponent == 0 else f"{digits[:-exponent]}.{digits[-exponent:]}"
    return f"-{body}" if minor < 0 else body


def allocate(minor: int, weights: list[int]) -> list[int]:
    """Split ``minor`` across positive ``weights`` using the largest-remainder rule.

    Parts are whole minor units and sum exactly to ``minor``. Negative amounts
    split the absolute value and negate every part.
    """
    if not weights:
        raise AmountError("weights list must not be empty")
    for w in weights:
        if w <= 0:
            raise AmountError(f"weights must be positive, got {w}")
    total_w = sum(weights)
    sign = -1 if minor < 0 else 1
    amount = abs(minor)
    floors = []
    remainders = []
    for w in weights:
        q, r = divmod(amount * w, total_w)
        floors.append(q)
        remainders.append(r)
    leftover = amount - sum(floors)
    order = sorted(range(len(weights)), key=lambda i: (-remainders[i], i))
    for i in order[:leftover]:
        floors[i] += 1
    return [sign * part for part in floors]


def convert(minor: int, rate, from_currency: str, to_currency: str) -> int:
    """Convert ``minor`` source minor units to target minor units at ``rate``.

    Rounds exactly once with round-half-even to the nearest whole target
    minor unit. Only positive rates are valid.
    """
    src_exp = exponent_of(from_currency)
    tgt_exp = exponent_of(to_currency)
    try:
        rate_d = Decimal(str(rate)) if isinstance(rate, float) else Decimal(rate)
    except (InvalidOperation, TypeError, ValueError):
        raise AmountError(f"invalid rate: {rate!r}") from None
    if not rate_d.is_finite() or rate_d <= 0:
        raise AmountError(f"rate must be positive, got {rate!r}")
    with localcontext() as ctx:
        ctx.prec = 60
        exact = Decimal(minor).scaleb(-src_exp) * rate_d * Decimal(10) ** tgt_exp
        result = exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)
    return int(result)
