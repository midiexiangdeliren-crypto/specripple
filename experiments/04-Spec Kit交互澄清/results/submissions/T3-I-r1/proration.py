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
    """Return the part of ``monthly`` covering the clamped overlap of
    ``[start, end]`` (inclusive day counting) with the billing period
    ``[period_start, period_end]`` (inclusive), rounded once half-up
    to whole minor units."""
    if period_start > period_end:
        return 0
    period_days = (period_end - period_start).days + 1
    billable_start = max(start, period_start)
    billable_end = min(end, period_end)
    billable_days = (billable_end - billable_start).days + 1
    if billable_days <= 0 or monthly == 0:
        return 0
    raw = Decimal(monthly) * Decimal(billable_days) / Decimal(period_days)
    return int(raw.quantize(Decimal(1), rounding=ROUND_HALF_UP))
