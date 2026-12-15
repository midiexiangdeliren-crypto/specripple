import pytest

from app import first_slot


@pytest.mark.parametrize("window,busy,duration,expected", [
    ((0, 60), [(40, 48), (-2, 12), (8, 30), (8, 30)], 10, 30),
    ((0, 10), [(3, 3)], 10, 0),
    ((0, 15), [(0, 9), (9, 12)], 3, 12),
    ((4, 4), [], 1, None),
    ((0, 9), [(4, 8)], 5, None),
    ((0, 11), [(-11, 0), (11, 21)], 11, 0),
])
def test_windows(window, busy, duration, expected):
    original = busy.copy()
    assert first_slot(window, busy, duration) == expected
    assert busy == original


@pytest.mark.parametrize("window,busy,duration", [
    ((0, 90), [(101, 100)], 4),
    ((2, 1), [], 1),
    ((0, 10), [], 0),
])
def test_invalid(window, busy, duration):
    with pytest.raises(ValueError):
        first_slot(window, busy, duration)
