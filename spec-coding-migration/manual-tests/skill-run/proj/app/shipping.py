"""Shipping cost rules for the storefront."""


def shipping_cost(subtotal_yuan: float) -> float:
    """Free shipping for orders of 129 yuan or more, else a flat 8 yuan fee."""
    if subtotal_yuan >= 129:
        return 0.0
    return 8.0
