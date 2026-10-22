"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Times are truncated to the minute, never rounded: ``90`` minutes renders as
    ``1h30`` and ``119`` minutes 59 seconds as ``1h59``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append ``m`` to the minutes segment of a mixed hour/minute
            value, e.g. ``1h30m``. Hour-only, minute-only and ``<1m`` forms are
            unchanged.

    Returns:
        str: the compact representation.
    """
    total = abs(int(delta.total_seconds()))
    minutes = total // 60
    if minutes < 1:
        return "<1m"
    hours, minutes = divmod(minutes, 60)
    if hours == 0:
        return f"{minutes}m"
    if minutes == 0:
        return f"{hours}h"
    return f"{hours}h{minutes:02d}" + ("m" if unit_suffix else "")
