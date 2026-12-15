import pytest

from pricing.money import AmountError, parse_amount


def test_over_precise_usd_rejected():
    with pytest.raises(AmountError):
        parse_amount("1.005", "USD")


def test_over_precise_jpy_rejected():
    with pytest.raises(AmountError):
        parse_amount("100.7", "JPY")


def test_sub_minor_usd_rejected():
    with pytest.raises(AmountError):
        parse_amount("0.001", "USD")


def test_trailing_zeros_accepted():
    assert parse_amount("1.200", "KWD") == 1200


def test_non_numeric_rejected():
    with pytest.raises(AmountError):
        parse_amount("abc", "USD")
