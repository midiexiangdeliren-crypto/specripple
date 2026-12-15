"""Proration of a monthly amount over a partial billing period."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP


class ProrationError(ValueError):
    """Raised when the requested period cannot be prorated."""


def prorate(
    monthly: int,
    start: date,
    end: date,
    period_start: date,
    period_end: date,
) -> int:
    """Return the part of ``monthly`` that covers ``[start, end)`` in the period."""
    if period_end < period_start:
        raise ProrationError(
            "billing period is reversed: period_end "
            f"({period_end}) is before period_start ({period_start})"
        )
    if period_end == period_start:
        raise ProrationError(
            "billing period is zero-length: period_start equals period_end "
            f"({period_start}); a zero-length period cannot be billed"
        )
    if end < start:
        raise ProrationError(
            "requested interval is reversed: end "
            f"({end}) is before start ({start})"
        )

    total_days = (period_end - period_start).days

    clamp_start = max(start, period_start)
    clamp_end = min(end, period_end)
    chargeable_days = max((clamp_end - clamp_start).days, 0)

    raw = Decimal(monthly) * Decimal(chargeable_days) / Decimal(total_days)
    return int(raw.quantize(Decimal(1), rounding=ROUND_HALF_UP))
