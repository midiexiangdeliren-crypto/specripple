import pytest

from pricing.money import (
    AmountError,
    allocate,
    convert,
    exponent_of,
    format_amount,
    parse_amount,
)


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


# --- US1: precise parsing without silent rounding ---


def test_exact_precision_parses_unchanged():
    assert parse_amount("12.34", "USD") == 1234
    assert parse_amount("1234", "JPY") == 1234
    assert parse_amount("0.123", "KWD") == 123


def test_over_precise_input_rejected():
    with pytest.raises(AmountError) as exc:
        parse_amount("12.345", "USD")
    assert "12.345" in str(exc.value)
    with pytest.raises(AmountError):
        parse_amount("12.345678", "USD")


def test_valid_inputs_parse_identically():
    assert parse_amount("12.34", "USD") == 1234
    assert parse_amount("12.00", "USD") == 1200
    assert parse_amount("0.01", "USD") == 1
    assert parse_amount("-3.05", "USD") == -305
    with pytest.raises(AmountError):
        parse_amount("not-a-number", "USD")


# --- US2: weighted allocation ---


def test_allocate_even_split_and_exact_sum():
    assert allocate(100, [1, 1, 2]) == [25, 25, 50]
    assert sum(allocate(1234, [2, 3, 5])) == 1234
    assert sum(allocate(999, [1, 1, 1, 1])) == 999


def test_allocate_largest_remainder():
    assert allocate(1, [1, 1, 1]) == [1, 0, 0]
    parts = allocate(2, [1, 1, 1])
    assert sum(parts) == 2
    assert parts == [1, 1, 0]
    assert all(p >= 0 for p in allocate(5, [1, 1000000]))


def test_allocate_invalid_input():
    with pytest.raises(AmountError):
        allocate(100, [])
    with pytest.raises(AmountError):
        allocate(100, [1, 0, 1])
    with pytest.raises(AmountError):
        allocate(100, [1, -1])
    with pytest.raises(AmountError):
        allocate(100, [1, "x"])
    assert allocate(0, [1, 2, 3]) == [0, 0, 0]
    parts = allocate(1, [1, 1000000])
    assert sum(parts) == 1 and min(parts) >= 0


# --- US3: conversion at an explicit rate ---


def test_convert_basic():
    assert convert(1000, 0.9, "USD", "EUR") == 900
    assert convert(1000, 100, "USD", "JPY") == 1000  # 10 USD * 100 = 1000 JPY
    assert convert(1234, 1, "USD", "KWD") == 12340  # 12.34 USD -> 12.340 KWD


def test_convert_half_even():
    assert convert(1, 0.5, "USD", "EUR") == 0
    assert convert(3, 0.5, "USD", "EUR") == 2  # 1.5 -> 2 (even)
    assert convert(1000, 0.915, "USD", "EUR") == 915


def test_convert_identity_and_invalid():
    assert convert(1000, 2.0, "USD", "USD") == 1000
    with pytest.raises(AmountError):
        convert(1000, 0, "USD", "EUR")
    with pytest.raises(AmountError):
        convert(1000, -1, "USD", "EUR")
    with pytest.raises(AmountError):
        convert(1000, 0.9, "USD", "XYZ")
    with pytest.raises(AmountError):
        convert(1000, 0.9, "XYZ", "EUR")


def test_exponent_of_known_and_unknown():
    assert exponent_of("USD") == 2
    assert exponent_of("JPY") == 0
    assert exponent_of("KWD") == 3
    with pytest.raises(AmountError):
        exponent_of("XYZ")
