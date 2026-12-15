import pytest

from pricing.money import AmountError, allocate


def test_equal_split_largest_remainder():
    parts = allocate(100, [1, 1, 1])
    assert parts == [34, 33, 33]
    assert sum(parts) == 100


def test_exact_split():
    parts = allocate(90, [1, 2])
    assert parts == [30, 60]
    assert sum(parts) == 90


def test_all_fractional_edge():
    parts = allocate(1, [1, 1, 1])
    assert parts == [1, 0, 0]
    assert sum(parts) == 1


def test_zero_amount():
    parts = allocate(0, [1, 2])
    assert parts == [0, 0]


def test_negative_amount():
    parts = allocate(-100, [1, 1, 1])
    assert parts == [-34, -33, -33]
    assert sum(parts) == -100


def test_single_weight():
    parts = allocate(50, [7])
    assert parts == [50]


def test_empty_weights_rejected():
    with pytest.raises(AmountError):
        allocate(10, [])


def test_zero_weight_rejected():
    with pytest.raises(AmountError):
        allocate(10, [1, 0, 1])


def test_negative_weight_rejected():
    with pytest.raises(AmountError):
        allocate(10, [1, -2])
