"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Durations are truncated to whole minutes, see
    ``docs/plans/compact-delta.md``: ``90`` minutes renders as ``1h30``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: when true, a two-part value such as ``1h30`` gains a
            trailing ``m`` (``1h30m``). Single-part forms are unchanged.
    """
    total = abs(int(delta.total_seconds()))
    minutes = total // 60
    if minutes < 1:
        return "<1m"
    h, m = divmod(minutes, 60)
    if h == 0:
        return f"{m}m"
    if m == 0:
        return f"{h}h"
    suffix = "m" if unit_suffix else ""
    return f"{h}h{m:02d}{suffix}"
