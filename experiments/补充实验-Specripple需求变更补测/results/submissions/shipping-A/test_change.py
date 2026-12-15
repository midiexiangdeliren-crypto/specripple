from app import quote


def test_standard_order_below_threshold_costs_8():
    # US1: standard orders below 129 yuan cost 8 yuan to ship.
    assert quote(100) == 8


def test_standard_order_at_threshold_ships_free():
    # US1: at or above 129 yuan they ship free.
    assert quote(129) == 0


def test_express_order_pays_surcharge():
    # US2: express orders pay a 12 yuan surcharge in addition to the
    # standard shipping charge.
    assert quote(50, express=True) == 20


def test_express_large_order_pays_surcharge_only():
    # US2: express surcharge applies even when standard shipping is free.
    assert quote(200, express=True) == 12
