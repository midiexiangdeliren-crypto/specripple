"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]

# 15 minute grid, see docs/plans/compact-delta-v2.md
_GRID_MINUTES = 15


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Times are snapped to a 15 minute grid: ``90`` minutes renders as ``1.5h``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: reserved for a future full-unit form, currently unused.
    """
    total_minutes = int(abs(delta.total_seconds())) // 60
    snapped = int(round(total_minutes / _GRID_MINUTES)) * _GRID_MINUTES
    if snapped < 60:
        return f"{snapped}m"
    hours = snapped / 60
    if hours == int(hours):
        return f"{int(hours)}h"
    return f"{hours:g}h"
