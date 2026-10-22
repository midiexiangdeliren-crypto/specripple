"""Checkout totals: discount, shipping and the amount to charge."""

from app.pricing import apply_discount

# Free shipping applies once the discounted amount reaches this value.
FREE_SHIPPING_THRESHOLD_YUAN = 199.0
FLAT_SHIPPING_FEE_YUAN = 8.0


def shipping_fee(amount_after_discount: float) -> float:
    """Free shipping at 199 yuan or more, else a flat 8 yuan fee."""
    if amount_after_discount >= FREE_SHIPPING_THRESHOLD_YUAN:
        return 0.0
    return FLAT_SHIPPING_FEE_YUAN


def order_total(subtotal_yuan: float, tier: str) -> dict:
    """Return the money breakdown for one order."""
    discounted = apply_discount(subtotal_yuan, tier)
    fee = shipping_fee(discounted)
    return {
        "subtotal": round(subtotal_yuan, 2),
        "discount": round(subtotal_yuan - discounted, 2),
        "discounted": discounted,
        "shipping": fee,
        "total": round(discounted + fee, 2),
    }
