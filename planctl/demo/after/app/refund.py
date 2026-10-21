"""Refund calculation."""

# 退款规则见 docs/plans/refund.md


def refund_window_days(tier: str) -> int:
    """All tiers share the same 30-day window."""
    return 30
