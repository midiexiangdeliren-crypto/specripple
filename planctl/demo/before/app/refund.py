"""Refund calculation."""

# 退款规则见 docs/plans/refund-redesign.md


def refund_window_days(tier: str) -> int:
    if tier == "gold":
        return 30
    return 7
