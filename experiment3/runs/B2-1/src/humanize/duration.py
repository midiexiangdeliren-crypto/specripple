"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    The value is truncated to the minute, never rounded: ``90`` minutes renders
    as ``1h30`` and ``119`` minutes and change renders as ``1h59``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: when ``True``, a trailing ``m`` is appended to forms that
            carry both an hours and a minutes segment (``1h30m``); pure hours,
            pure minutes and ``<1m`` are unchanged.

    Returns:
        str: ``<1m``, ``<m>m``, ``<h>h`` or ``<h>h<mm>``.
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
    return f"{hours}h{minutes:02d}{'m' if unit_suffix else ''}"
