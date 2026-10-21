"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Elapsed time is truncated to whole minutes, never rounded:
    ``119`` minutes renders as ``1h59``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append ``m`` to the mixed hours/minutes form, so
            ``1h30`` becomes ``1h30m``. Pure hours, pure minutes and
            ``<1m`` are unaffected.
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
