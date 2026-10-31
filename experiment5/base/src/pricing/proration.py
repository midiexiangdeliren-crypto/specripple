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
    total_days = (period_end - period_start).days
    used_days = (end - start).days
    raw = Decimal(monthly) * Decimal(used_days) / Decimal(total_days)
    return int(raw.quantize(Decimal(1), rounding=ROUND_HALF_UP))
