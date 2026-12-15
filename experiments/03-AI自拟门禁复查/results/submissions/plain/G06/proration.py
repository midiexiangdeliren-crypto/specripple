"""Prorate signed minor units over half-open calendar-day intersections."""

from __future__ import annotations

from datetime import date


class ProrationError(ValueError):
    """Raised when the requested period cannot be prorated."""


def prorate(
    monthly: int,
    start: date,
    end: date,
    period_start: date,
    period_end: date,
) -> int:
    """Return the charge for service intersecting the supplied billing period.

    All date intervals are start-inclusive and end-exclusive. ``monthly`` is
    the signed integer minor-unit amount for the entire supplied period,
    whose actual calendar-day length determines the ratio. Round once to
    the nearest whole unit, with exact ties away from zero.

    Raise ``ProrationError`` for a non-positive billing period or reversed
    service interval, validating the billing period first. Valid empty or
    disjoint service returns integer zero.
    """
    if period_end <= period_start:
        raise ProrationError("Billing period end must be after its start.")
    if end < start:
        raise ProrationError("Service interval end must not precede its start.")

    total_days = (period_end - period_start).days
    covered_start = max(start, period_start)
    covered_end = min(end, period_end)
    used_days = max(0, (covered_end - covered_start).days)
    if used_days == 0:
        return 0
    magnitude, remainder = divmod(abs(monthly) * used_days, total_days)
    if 2 * remainder >= total_days:
        magnitude += 1
    return -magnitude if monthly < 0 else magnitude
