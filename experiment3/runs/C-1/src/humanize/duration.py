"""Compact duration formatting.

Added in 2026-06 so log lines can carry short elapsed times without the
prose of :func:`humanize.naturaldelta`.

The behaviour is defined by docs/plans/compact-delta.md: elapsed times are
truncated to whole minutes, never rounded.
"""

from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Return the shortest readable form of ``delta``.

    Times are truncated to whole minutes: ``90`` minutes renders as ``1h30``.
    The minute field is zero-padded to two digits, e.g. ``1h05``. Durations
    under one minute render as ``<1m``.

    Args:
        delta: elapsed time; negative values are treated as absolute.
        unit_suffix: append ``m`` to the hours-and-minutes form, giving
            ``1h30m``. Pure hours (``2h``), pure minutes (``45m``) and
            ``<1m`` are unchanged.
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
    compact = f"{hours}h{minutes:02d}"
    return f"{compact}m" if unit_suffix else compact
