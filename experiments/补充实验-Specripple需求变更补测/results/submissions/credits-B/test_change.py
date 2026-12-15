from app import credits


def test_group_class_costs_three_per_seat_single_seat():
    # US1: a group class costs 3 credits per seat, including one-person bookings.
    assert credits("group", seats=1) == 3


def test_group_class_costs_three_per_seat_multi_seat():
    # US1: rate scales per seat at 3 credits each.
    assert credits("group", seats=4) == 12


def test_evening_group_class_adds_flat_two_credit_fee_two_seats():
    # US2: an evening group class adds a single 2-credit fee per booking.
    assert credits("group", seats=2, evening=True) == 8


def test_evening_group_class_adds_flat_fee_per_booking_not_per_seat():
    # US2: the 2-credit evening fee does not scale with seat count.
    assert credits("group", seats=5, evening=True) == 17
