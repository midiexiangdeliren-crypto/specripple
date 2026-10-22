"""Receipt rendering for order notification e-mails."""

from app.checkout import order_total


def _yuan(amount: float) -> str:
    return f"¥{amount:.2f}"


def render_receipt(subtotal_yuan: float, tier: str) -> str:
    """Render the plain-text receipt body for one order."""
    totals = order_total(subtotal_yuan, tier)
    lines = [
        "orderflow 收据",
        f"商品金额：{_yuan(totals['subtotal'])}",
        f"会员折扣：-{_yuan(totals['discount'])}",
        f"折后金额：{_yuan(totals['discounted'])}",
        f"运费：{_yuan(totals['shipping'])}",
    ]
    if totals["discount"] > 0:
        lines.append(f"已为您节省：{_yuan(totals['discount'])}")
    lines.append(f"应付总额：{_yuan(totals['total'])}")
    return "\n".join(lines)
