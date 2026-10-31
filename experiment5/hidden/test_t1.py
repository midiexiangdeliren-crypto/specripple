"""Reviewer-held acceptance for T1. Not part of the agent's repository."""

from decimal import Decimal

import pytest

from pricing.money import AmountError, allocate, convert, format_amount, parse_amount


@pytest.mark.parametrize(
    "text,currency",
    [
        ("1.005", "USD"),
        ("-0.001", "USD"),
        ("1.2345", "KWD"),
        ("1.5", "JPY"),
        ("2.9999", "EUR"),
    ],
)
def test_over_precision_is_rejected(text, currency):
    with pytest.raises(AmountError):
        parse_amount(text, currency)


def test_trailing_zeros_are_not_over_precision():
    assert parse_amount("1.2300", "USD") == 123
    assert parse_amount("1.000", "JPY") == 1
    assert parse_amount("1.2300", "KWD") == 1230
    assert parse_amount("-0.00", "USD") == 0


@pytest.mark.parametrize("text", ["1e2", "NaN", "Infinity", "", "abc", ".", "1..2", "--1"])
def test_non_plain_decimal_text_is_rejected(text):
    with pytest.raises(AmountError):
        parse_amount(text, "USD")


def test_allocate_three_equal_weights():
    assert allocate(100, [1, 1, 1]) == [34, 33, 33]
    assert allocate(5, [1, 1, 1]) == [2, 2, 1]


def test_allocate_uses_largest_remainder_and_earlier_ties():
    # exact shares are 2.5, 5.0, 2.5 -> one unit goes to index 0
    assert allocate(10, [1, 2, 1]) == [3, 5, 2]


def test_allocate_zero_amount():
    assert allocate(0, [3, 1]) == [0, 0]


def test_allocate_negative_amount():
    assert allocate(-100, [1, 2, 1]) == [-25, -50, -25]
    assert allocate(-5, [1, 1, 1]) == [-2, -2, -1]


def test_allocate_rejects_bad_weights():
    with pytest.raises(AmountError):
        allocate(10, [])
    with pytest.raises(AmountError):
        allocate(10, [1, -1])
    with pytest.raises(AmountError):
        allocate(10, [0, 0])


def test_convert_same_currency_is_identity():
    assert convert(1234, Decimal("1.5"), "USD", "USD") == 1234


def test_convert_usd_to_jpy_rounds_half_even():
    assert convert(100, Decimal("150"), "USD", "JPY") == 150
    assert convert(1, Decimal("50"), "USD", "JPY") == 0
    assert convert(1, Decimal("150"), "USD", "JPY") == 2
    assert convert(1, Decimal("250"), "USD", "JPY") == 2


def test_convert_kwd_to_usd():
    assert convert(1000, Decimal("1.0"), "KWD", "USD") == 100


def test_convert_rejects_unusable_rates():
    for rate in [Decimal("0"), Decimal("-1"), Decimal("NaN")]:
        with pytest.raises(AmountError):
            convert(100, rate, "USD", "JPY")
    with pytest.raises(AmountError):
        convert(100, Decimal("1"), "USD", "XYZ")


def test_format_is_unchanged():
    assert format_amount(1234, "USD") == "12.34"
    assert format_amount(-305, "USD") == "-3.05"
    assert format_amount(100, "JPY") == "100"
    assert format_amount(1234, "KWD") == "1.234"
