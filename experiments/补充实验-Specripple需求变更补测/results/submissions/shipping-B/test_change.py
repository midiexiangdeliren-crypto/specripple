from app import quote


def test_mid_range_standard_order_costs_eight_yuan():
    # US1: subtotals between 99 and 128 must cost 8 yuan under the 129 threshold.
    assert quote(100) == 8


def test_threshold_boundary_below_is_eight_yuan():
    # US1: 128 is below the 129 free-shipping threshold.
    assert quote(128) == 8


def test_threshold_boundary_at_is_free():
    # US1: at exactly 129 yuan shipping is free.
    assert quote(129) == 0


def test_express_surcharge():
    # US2: express adds a 12 yuan surcharge on top of standard shipping.
    assert quote(50, express=True) == 20


def test_express_surcharge_on_free_standard_shipping():
    # US2: a 129 yuan express order pays only the 12 yuan surcharge.
    assert quote(129, express=True) == 12
