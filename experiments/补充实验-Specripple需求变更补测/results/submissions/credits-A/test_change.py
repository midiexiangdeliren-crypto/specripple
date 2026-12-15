from app import credits


# US1: A group class costs 3 credits per seat, including a booking for one person.
def test_group_single_seat():
    assert credits("group", seats=1) == 3


def test_group_multiple_seats():
    assert credits("group", seats=4) == 12


# US2: An evening group class adds a single 2-credit fee per booking,
# even when multiple seats are booked.
def test_evening_group_single_seat():
    assert credits("group", seats=1, evening=True) == 5


def test_evening_group_multiple_seats_single_fee():
    assert credits("group", seats=4, evening=True) == 14
