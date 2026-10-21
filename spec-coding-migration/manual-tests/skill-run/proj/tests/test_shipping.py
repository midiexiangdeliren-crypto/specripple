from app.shipping import shipping_cost


def test_free_at_threshold():
    assert shipping_cost(129) == 0.0


def test_free_above_threshold():
    assert shipping_cost(150) == 0.0


def test_flat_fee_below_threshold():
    assert shipping_cost(98.99) == 8.0


def test_flat_fee_just_below_new_threshold():
    assert shipping_cost(128.99) == 8.0


def test_flat_fee_at_old_threshold():
    assert shipping_cost(99) == 8.0
