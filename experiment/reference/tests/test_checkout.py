from app.checkout import order_total, shipping_fee


def test_free_shipping_at_threshold():
    assert shipping_fee(199) == 0.0


def test_flat_fee_just_below_threshold():
    assert shipping_fee(198.99) == 8.0


def test_regular_order_breakdown():
    totals = order_total(250, "regular")
    assert totals == {
        "subtotal": 250.0,
        "discount": 0.0,
        "discounted": 250.0,
        "shipping": 0.0,
        "total": 250.0,
    }


def test_gold_order_gets_new_discount_and_pays_shipping():
    totals = order_total(200, "gold")
    assert totals["discount"] == 24.0
    assert totals["discounted"] == 176.0
    assert totals["shipping"] == 8.0
    assert totals["total"] == 184.0


def test_small_silver_order_pays_shipping():
    totals = order_total(80, "silver")
    assert totals["discounted"] == 76.0
    assert totals["shipping"] == 8.0
    assert totals["total"] == 84.0
