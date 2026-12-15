import pytest

from app import first_slot


def test_gap_before_later_booking():
    assert first_slot((10, 60), [(20, 30), (50, 60)], 10) == 10


def test_unsorted_overlapping_duplicates():
    assert first_slot((0, 100), [(50, 60), (10, 20), (10, 20), (15, 40)], 10) == 0
    assert first_slot((0, 100), [(50, 60), (10, 20), (10, 20), (15, 40)], 12) == 60
    assert first_slot((0, 100), [(50, 60), (40, 70), (0, 30)], 10) == 30


def test_busy_outside_window():
    assert first_slot((10, 60), [(0, 15)], 10) == 15
    assert first_slot((10, 60), [(70, 80)], 10) == 10
    assert first_slot((10, 60), [(0, 100)], 10) is None


def test_empty_busy_entries():
    assert first_slot((10, 60), [(20, 20)], 10) == 10
    assert first_slot((10, 60), [(5, 5), (15, 15)], 10) == 10


def test_slot_may_end_exactly_at_busy_start_or_window_end():
    assert first_slot((10, 60), [(20, 30)], 10) == 10
    assert first_slot((10, 60), [], 50) == 10
    assert first_slot((10, 60), [], 51) is None


def test_empty_window_has_no_slot():
    assert first_slot((10, 10), [], 1) is None


def test_busy_list_not_mutated():
    busy = [(20, 30), (10, 15)]
    first_slot((0, 60), busy, 5)
    assert busy == [(20, 30), (10, 15)]


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        first_slot((60, 10), [], 10)
    with pytest.raises(ValueError):
        first_slot((10, 60), [], 0)
    with pytest.raises(ValueError):
        first_slot((10, 60), [(30, 20)], 10)
    with pytest.raises(ValueError):
        first_slot((10, 60), [(10, 20), (100, 90)], 10)  # invalid even outside window
