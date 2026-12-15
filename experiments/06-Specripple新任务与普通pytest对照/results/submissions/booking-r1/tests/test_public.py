from app import first_slot


def test_legacy_empty_schedule():
    assert first_slot((10, 60), [], 20) == 10


def test_legacy_no_fit():
    assert first_slot((10, 60), [(10, 55)], 10) is None


def test_find_gap_before_later_booking():
    assert first_slot((10, 60), [(20, 30), (50, 60)], 10) == 10
