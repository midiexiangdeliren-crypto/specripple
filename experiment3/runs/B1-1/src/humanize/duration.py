"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Duration is truncated to whole minutes: ``90`` minutes renders as ``1h30``.
    ``unit_suffix=True`` appends ``m`` to forms that have both an hour and a
    minute part, e.g. ``1h30m``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append the minute unit to the ``1h30`` form.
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
    suffix = "m" if unit_suffix else ""
    return f"{hours}h{minutes:02d}{suffix}"
