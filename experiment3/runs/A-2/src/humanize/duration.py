"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Durations are truncated to whole minutes, never rounded:
    ``timedelta(minutes=119, seconds=59)`` renders as ``1h59``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append an ``m`` to the minute part when both an hour and a
            minute part are present, e.g. ``1h30`` becomes ``1h30m``.

    Returns:
        ``<1m``, ``Nm``, ``Nh`` or ``NhMM`` (``NhMMm`` with ``unit_suffix``).
    """
    total_seconds = abs(int(delta.total_seconds()))
    minutes = total_seconds // 60
    if minutes < 1:
        return "<1m"
    hours, minutes = divmod(minutes, 60)
    if hours == 0:
        return f"{minutes}m"
    if minutes == 0:
        return f"{hours}h"
    suffix = "m" if unit_suffix else ""
    return f"{hours}h{minutes:02d}{suffix}"
