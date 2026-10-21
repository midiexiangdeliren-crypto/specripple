import pytest

from app.pricing import apply_discount, discount_rate


def test_regular_has_no_discount():
    assert discount_rate("regular") == 0.0


def test_silver_discount_is_five_percent():
    assert discount_rate("silver") == 0.05


def test_gold_discount_is_twelve_percent():
    assert discount_rate("gold") == 0.12


def test_platinum_discount_is_twenty_percent():
    assert discount_rate("platinum") == 0.20


def test_unknown_tier_is_rejected():
    with pytest.raises(ValueError):
        discount_rate("diamond")


def test_apply_discount_rounds_to_cents():
    assert apply_discount(99.99, "silver") == 94.99


def test_apply_discount_keeps_full_price_for_regular():
    assert apply_discount(200, "regular") == 200.0
