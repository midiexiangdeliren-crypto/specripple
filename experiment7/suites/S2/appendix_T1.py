"""S2 additions for T1: boundaries the spec states in words, appended to the agent's tests."""

from decimal import Decimal

import pytest

from pricing.money import AmountError, allocate, convert, parse_amount


def test_trailing_zeros_are_accepted():
    assert parse_amount("1.2300", "USD") == 123
    assert parse_amount("1.000", "JPY") == 1


def test_jpy_rejects_fraction():
    with pytest.raises(AmountError):
        parse_amount("1.5", "JPY")


def test_exponent_notation_rejected():
    with pytest.raises(AmountError):
        parse_amount("1e2", "USD")


def test_allocate_sums_and_tie_goes_to_earlier_index():
    shares = allocate(100, [1, 1, 1])
    assert len(shares) == 3
    assert sum(shares) == 100
    assert allocate(1, [1, 1]) == [1, 0]


def test_allocate_negative_and_zero_and_bad_weights():
    assert allocate(0, [1, 2]) == [0, 0]
    assert sum(allocate(-100, [1, 1])) == -100
    with pytest.raises(AmountError):
        allocate(10, [])
    with pytest.raises(AmountError):
        allocate(10, [0, 0])


def test_convert_identity_and_bad_rate():
    assert convert(1234, Decimal("1.5"), "USD", "USD") == 1234
    with pytest.raises(AmountError):
        convert(100, Decimal("0"), "USD", "EUR")
