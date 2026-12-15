"""Proration of a monthly amount over a partial billing period."""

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
    """Prorate a supplied-period amount over overlapping calendar days.

    ``monthly`` is signed integer minor units for the entire supplied billing
    period. Both intervals are half-open; only their intersection is billable.
    Round once to whole minor units, with exact halves away from zero.
    Empty intersections return zero. Raise ``ProrationError`` for a nonpositive
    billing period or a reversed request, validating the billing period first
    even when the amount or overlap is zero.
    """
    if period_end <= period_start:
        raise ProrationError("Billing period end must be after its start")
    if end < start:
        raise ProrationError("Requested interval end must not precede its start")
    total_days = (period_end - period_start).days
    effective_start = max(start, period_start)
    effective_end = min(end, period_end)
    billable_days = (effective_end - effective_start).days
    if billable_days <= 0:
        return 0
    quotient, remainder = divmod(abs(monthly) * billable_days, total_days)
    if 2 * remainder >= total_days:
        quotient += 1
    return -quotient if monthly < 0 else quotient
