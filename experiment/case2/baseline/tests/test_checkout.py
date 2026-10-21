from app.checkout import order_total, shipping_fee


def test_free_shipping_at_threshold():
    assert shipping_fee(99) == 0.0


def test_flat_fee_just_below_threshold():
    assert shipping_fee(98.99) == 8.0


def test_regular_order_breakdown():
    totals = order_total(120, "regular")
    assert totals == {
        "subtotal": 120.0,
        "discount": 0.0,
        "discounted": 120.0,
        "shipping": 0.0,
        "total": 120.0,
    }


def test_gold_order_gets_discount_and_free_shipping():
    totals = order_total(200, "gold")
    assert totals["discount"] == 20.0
    assert totals["discounted"] == 180.0
    assert totals["shipping"] == 0.0
    assert totals["total"] == 180.0


def test_small_silver_order_pays_shipping():
    totals = order_total(80, "silver")
    assert totals["discounted"] == 76.0
    assert totals["shipping"] == 8.0
    assert totals["total"] == 84.0
