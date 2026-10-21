"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.

The adopted rules truncate to the minute; see
``docs/plans/compact-delta-2026-09-27.md``.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    The value is truncated (never rounded) to whole minutes: ``90`` minutes
    renders as ``1h30`` and ``119`` minutes 59 seconds renders as ``1h59``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append ``m`` to the hours-and-minutes form, e.g.
            ``1h30m``. Forms that already carry an unambiguous unit
            (``2h``, ``45m``, ``<1m``) are left unchanged.

    Returns:
        One of ``<1m``, ``{minutes}m``, ``{hours}h`` or ``{hours}h{minutes:02d}``,
        with a trailing ``m`` on the last form when ``unit_suffix`` is true.
    """
    total_minutes = abs(int(delta.total_seconds())) // 60
    if total_minutes < 1:
        return "<1m"
    hours, minutes = divmod(total_minutes, 60)
    if hours == 0:
        return f"{minutes}m"
    if minutes == 0:
        return f"{hours}h"
    return f"{hours}h{minutes:02d}" + ("m" if unit_suffix else "")
