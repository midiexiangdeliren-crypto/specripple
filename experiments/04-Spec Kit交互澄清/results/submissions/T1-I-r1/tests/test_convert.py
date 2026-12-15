import pytest

from pricing.money import AmountError, convert


def test_exact_conversion():
    assert convert(1234, 0.5, "USD", "EUR") == 617


def test_half_even_tie():
    assert convert(1001, 0.5, "USD", "EUR") == 500


def test_same_currency():
    assert convert(100, 1, "USD", "USD") == 100


def test_zero_rate_rejected():
    with pytest.raises(AmountError):
        convert(100, 0, "USD", "EUR")


def test_negative_rate_rejected():
    with pytest.raises(AmountError):
        convert(100, -0.5, "USD", "EUR")


def test_unknown_currency_rejected():
    with pytest.raises(AmountError):
        convert(100, 0.5, "USD", "XYZ")
