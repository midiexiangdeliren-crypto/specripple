"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Durations are truncated to the minute; no rounding is performed. For
    example, ``119`` minutes and ``59`` seconds renders as ``1h59``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: when true, append ``m`` to the hours-and-minutes form,
            e.g. ``1h30m``. Pure hours, pure minutes and ``<1m`` are unchanged.

    Returns:
        A compact string such as ``<1m``, ``45m``, ``2h`` or ``1h30``.
    """
    # See docs/plans/compact-delta-2026-09-27.md
    total = abs(int(delta.total_seconds()))
    minutes = total // 60

    if minutes < 1:
        return "<1m"

    h, m = divmod(minutes, 60)
    if h == 0:
        return f"{m}m"
    if m == 0:
        return f"{h}h"

    compact = f"{h}h{m:02d}"
    return f"{compact}m" if unit_suffix else compact
