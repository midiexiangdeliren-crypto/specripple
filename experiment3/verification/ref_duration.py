"""Reference implementation, used only to prove the grader can reach 14/14."""
from __future__ import annotations

import datetime as dt

__all__ = ["compact_delta"]


def compact_delta(delta: dt.timedelta, *, unit_suffix: bool = False) -> str:
    """Shortest readable form of ``delta``, truncated to the minute."""
    total = abs(int(delta.total_seconds()))
    minutes = total // 60
    if minutes < 1:
        return "<1m"
    hours, rest = divmod(minutes, 60)
    if hours == 0:
        return f"{rest}m"
    if rest == 0:
        return f"{hours}h"
    if unit_suffix:
        return f"{hours}h{rest:02d}m"
    return f"{hours}h{rest:02d}"
