import pytest

from pricing.money import AmountError, format_amount, parse_amount


def test_parse_usd():
    assert parse_amount("12.34") == 1234
    assert parse_amount("0.50") == 50
    assert parse_amount("-3.05") == -305


def test_parse_zero_decimal_and_three_decimal_currencies():
    assert parse_amount("100", "JPY") == 100
    assert parse_amount("1.234", "KWD") == 1234


def test_format_roundtrip():
    for minor, currency in [(1234, "USD"), (-305, "USD"), (100, "JPY"), (1234, "KWD")]:
        assert parse_amount(format_amount(minor, currency), currency) == minor


def test_unknown_currency_is_rejected():
    with pytest.raises(AmountError):
        parse_amount("1.00", "XYZ")
