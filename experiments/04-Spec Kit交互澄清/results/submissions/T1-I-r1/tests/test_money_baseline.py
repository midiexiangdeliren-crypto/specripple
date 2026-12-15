import pytest

from pricing.money import AmountError, exponent_of, format_amount, parse_amount


def test_parse_valid_usd():
    assert parse_amount("12.34", "USD") == 1234


def test_parse_valid_jpy():
    assert parse_amount("100", "JPY") == 100


def test_parse_valid_kwd():
    assert parse_amount("1.234", "KWD") == 1234


def test_parse_non_numeric_rejected():
    with pytest.raises(AmountError):
        parse_amount("abc", "USD")


def test_unknown_currency_rejected_via_exponent_of():
    with pytest.raises(AmountError):
        exponent_of("XYZ")


def test_format_round_trip():
    for minor, currency in [(1234, "USD"), (-305, "USD"), (100, "JPY"), (1234, "KWD")]:
        assert parse_amount(format_amount(minor, currency), currency) == minor
