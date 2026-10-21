"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]

# Truncation rules and examples: docs/plans/compact-delta.md


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Durations are truncated to the minute, never rounded: ``90`` minutes
    renders as ``1h30`` and ``119`` minutes as ``1h59``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append ``m`` to forms that carry both an hour and a minute
            segment (``1h30m``). ``<1m``, pure minutes (``45m``) and pure hours
            (``2h``) are left unchanged.

    Returns:
        str: the compact form, e.g. ``"<1m"``, ``"45m"``, ``"2h"``, ``"1h30"``.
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
