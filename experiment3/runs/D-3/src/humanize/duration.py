"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Elapsed time is truncated to whole minutes, never rounded, and rendered as
    ``<h>h<mm>``: 90 minutes is ``1h30`` while 59 minutes 59 seconds is ``59m``.
    See ``docs/plans/compact-delta-2026-09-27.md``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append the trailing ``m`` unit to the mixed hour and
            minute form (``1h30m``). Pure hours (``2h``), pure minutes
            (``45m``) and ``<1m`` are unaffected.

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
    suffix = "m" if unit_suffix else ""
    return f"{hours}h{minutes:02d}{suffix}"
