"""Monthly export helpers used by finance."""

from legacy.rates_export import EXPORT_FREE_SHIPPING_THRESHOLD_YUAN, EXPORT_RATES


def rate_snapshot() -> dict:
    """Return the rate table and threshold that the finance export writes out."""
    return {
        "rates": dict(EXPORT_RATES),
        "free_shipping_threshold_yuan": EXPORT_FREE_SHIPPING_THRESHOLD_YUAN,
    }
