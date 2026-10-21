"""Membership discount rules for the orderflow storefront."""

# Discount rates by membership tier. The keys are the tier names accepted by
# the public API; adding a tier here is the only place the rate is defined.
TIER_RATES = {
    "regular": 0.00,
    "silver": 0.05,
    "gold": 0.12,
    "platinum": 0.20,
}


def discount_rate(tier: str) -> float:
    """Return the discount rate for a membership tier.

    Unknown tiers are a caller bug, not a silent fallback to "regular".
    """
    try:
        return TIER_RATES[tier]
    except KeyError:
        raise ValueError(f"unknown membership tier: {tier}") from None


def apply_discount(subtotal_yuan: float, tier: str) -> float:
    """Return the subtotal after the tier discount, rounded to cents."""
    return round(subtotal_yuan * (1 - discount_rate(tier)), 2)
