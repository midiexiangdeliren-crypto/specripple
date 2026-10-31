"""Reference solution for T3 (not shipped to agents)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP


class ProrationError(ValueError):
    pass


def prorate(
    monthly: int,
    start: date,
    end: date,
    period_start: date,
    period_end: date,
) -> int:
    if monthly < 0:
        raise ProrationError("monthly must not be negative")
    if period_start >= period_end:
        raise ProrationError("billing period must be non-empty")

    covered_start = max(start, period_start)
    covered_end = min(end, period_end)
    if covered_end <= covered_start:
        return 0

    covered_days = (covered_end - covered_start).days
    total_days = (period_end - period_start).days
    raw = Decimal(monthly) * Decimal(covered_days) / Decimal(total_days)
    return int(raw.quantize(Decimal(1), rounding=ROUND_HALF_UP))
