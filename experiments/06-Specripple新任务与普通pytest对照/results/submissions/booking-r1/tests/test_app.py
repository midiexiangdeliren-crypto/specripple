import pytest

from app import first_slot


def test_gap_between_bookings():
    assert first_slot((0, 60), [(3, 30), (40, 50)], 5) == 30


def test_unsorted_overlapping_busy():
    assert first_slot((0, 100), [(30, 60), (0, 35), (55, 70)], 20) == 70


def test_duplicate_busy_entries():
    assert first_slot((0, 50), [(10, 20), (10, 20)], 12) == 20


def test_busy_outside_window():
    assert first_slot((10, 60), [(0, 15), (70, 90)], 10) == 15


def test_equal_ends_is_empty():
    assert first_slot((0, 50), [(10, 10)], 10) == 0


def test_slot_may_end_at_busy_start():
    assert first_slot((0, 100), [(30, 40)], 30) == 0


def test_slot_may_end_at_window_end():
    assert first_slot((0, 100), [(0, 40)], 60) == 40


def test_empty_window_has_no_slot():
    assert first_slot((10, 10), [], 1) is None


def test_does_not_mutate_busy():
    busy = [(30, 40), (0, 10)]
    first_slot((0, 100), busy, 5)
    assert busy == [(30, 40), (0, 10)]


def test_invalid_busy_entry_outside_window():
    with pytest.raises(ValueError):
        first_slot((0, 10), [(50, 40)], 1)


def test_reversed_window_raises():
    with pytest.raises(ValueError):
        first_slot((10, 5), [], 1)


def test_non_positive_duration_raises():
    with pytest.raises(ValueError):
        first_slot((0, 10), [], 0)
