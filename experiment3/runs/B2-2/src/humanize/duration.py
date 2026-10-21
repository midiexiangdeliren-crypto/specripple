"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]

# Whole-minute truncation, see docs/plans/compact-delta.md


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Elapsed time is truncated to whole minutes: 119m59s renders as ``1h59``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append ``m`` to the minutes of an hours+minutes form,
            e.g. ``1h30m``. Pure hour, pure minute and ``<1m`` forms are
            unchanged.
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
