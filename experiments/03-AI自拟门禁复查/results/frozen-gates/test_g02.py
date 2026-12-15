"""G02 gate: exact multi-currency money (pricing.money).

Evidence: G02.md brief, AI specification, Public Money API Contract.
Covers parse/format compatibility, allocate largest-remainder, convert rounding.
"""

from decimal import Decimal

import pytest

from pricing.money import (
    AmountError,
    allocate,
    convert,
    exponent_of,
    format_amount,
    parse_amount,
)

# --- Currency exponents (FR-001) -------------------------------------------


def test_currency_exponents_preserved():
    assert exponent_of("USD") == 2
    assert exponent_of("EUR") == 2
    assert exponent_of("JPY") == 0
    assert exponent_of("KWD") == 3


def test_exponent_of_unknown_currency():
    with pytest.raises(AmountError):
        exponent_of("GBP")
    with pytest.raises(AmountError):
        exponent_of("usd")  # case-sensitive


# --- parse_amount: exact values (US1, FR-002/003) ---------------------------


@pytest.mark.parametrize(
    "text,currency,expected",
    [
        ("12.34", "USD", 1234),
        ("12.34", "EUR", 1234),
        ("100", "JPY", 100),
        ("1.234", "KWD", 1234),
        ("  -3.0500  ", "USD", -305),  # whitespace + trailing zeros
        ("1.2300", "USD", 123),
        ("1e2", "JPY", 100),  # scientific notation, representable
        ("-0.00", "USD", 0),  # negative zero parses as zero
        ("0", "USD", 0),
        ("12.34", "USD", 1234),  # default currency is USD
    ],
)
def test_parse_amount_exact(text, currency, expected):
    assert parse_amount(text, currency) == expected


def test_parse_amount_default_currency_is_usd():
    assert parse_amount("12.34") == 1234


@pytest.mark.parametrize(
    "text,currency",
    [
        ("1.001", "USD"),  # sub-minor precision, would round
        ("1.1", "JPY"),
        ("1.2345", "KWD"),
        ("0.001", "USD"),  # rejected even though rounding yields zero
        ("NaN", "USD"),
        ("Infinity", "USD"),
        ("-Infinity", "USD"),
        ("12.3.4", "USD"),  # malformed
        ("abc", "USD"),
        ("", "USD"),
        ("1.23", "GBP"),  # unknown currency
        ("1.23", "usd"),  # wrong case
    ],
)
def test_parse_amount_rejects(text, currency):
    with pytest.raises(AmountError):
        parse_amount(text, currency)


# --- format_amount compatibility (FR-004) -----------------------------------


@pytest.mark.parametrize(
    "minor,currency",
    [
        (1234, "USD"),
        (-305, "USD"),
        (0, "USD"),
        (100, "JPY"),
        (-7, "JPY"),
        (1234, "KWD"),
        (5, "EUR"),
        (-1, "EUR"),
    ],
)
def test_format_parse_round_trip(minor, currency):
    assert parse_amount(format_amount(minor, currency), currency) == minor


# --- allocate (US2, FR-005/006/007) -----------------------------------------


@pytest.mark.parametrize(
    "amount,weights,expected",
    [
        (100, [1, 1, 1], [34, 33, 33]),
        (5, [1, 2], [2, 3]),  # remainder to largest fractional entitlement
        (-100, [1, 1, 1], [-34, -33, -33]),  # sign-reversed positive allocation
        (7, [0, 1, 0], [0, 7, 0]),  # zero weights get zero
        (0, (1, 2), [0, 0]),  # tuple input, zero amount
        (7, [4], [7]),  # single recipient gets everything
        (1, [1, 1, 1], [1, 0, 0]),  # tie broken by original order
        (2, [1, 1, 1], [1, 1, 0]),
        (100, [2, 2, 2], [34, 33, 33]),  # scaled weights, same shares
        (100, [1, 2, 1], [25, 50, 25]),
    ],
)
def test_allocate_valid(amount, weights, expected):
    assert allocate(amount, weights) == expected


def test_allocate_total_preserved_positive_and_negative():
    assert sum(allocate(101, [1, 2, 3])) == 101
    assert sum(allocate(-101, [1, 2, 3])) == -101


def test_allocate_is_deterministic():
    assert allocate(100, [1, 1, 1]) == allocate(100, [1, 1, 1])


def test_allocate_does_not_mutate_weights():
    weights = [1, 2, 0]
    allocate(10, weights)
    assert weights == [1, 2, 0]


def test_allocate_returns_new_list():
    weights = [1, 1]
    result = allocate(10, weights)
    assert result is not weights


@pytest.mark.parametrize(
    "amount,weights",
    [
        (0, []),  # empty weights
        (0, [0]),  # all-zero weights
        (100, [0, 0, 0]),
        (100, [1, -1]),  # negative weight
        (100, [1.5, 1]),  # fractional weight
        (100, [True, 1]),  # bool weight
        (True, [1]),  # bool amount
        (10.0, [1]),  # non-integer amount
        (100, "12"),  # string is not an ordered int collection
        (100, {1, 1}),  # set not accepted
        (100, 5),  # scalar
        (100, None),
    ],
)
def test_allocate_rejects_invalid(amount, weights):
    with pytest.raises(AmountError):
        allocate(amount, weights)


# --- convert (US3, FR-008..011) ----------------------------------------------


@pytest.mark.parametrize(
    "amount,rate,src,dst,expected",
    [
        (100, "150", "USD", "JPY", 150),
        (1234, 3, "KWD", "USD", 370),  # integer rate
        (100, "0.0065", "JPY", "USD", 65),
        (1, "0.5", "USD", "EUR", 1),  # positive half tie away from zero
        (-1, "0.5", "USD", "EUR", -1),  # negative half tie away from zero
        (100, "2", "USD", "USD", 200),  # equal currencies still apply rate
        (0, "1.5", "USD", "JPY", 0),  # zero amount, valid rate
        (100, Decimal("150"), "USD", "JPY", 150),  # Decimal rate
        (10**12, "3", "KWD", "USD", 3 * 10**11),  # large amount, no precision loss
        (123456789, "0.0065", "JPY", "USD", 802469),  # long finite rate
    ],
)
def test_convert_valid(amount, rate, src, dst, expected):
    assert convert(amount, rate, src, dst) == expected


def test_convert_tie_away_from_zero_two_decimals():
    # 5 USD minor = 0.05 major * 0.5 = 0.025 EUR major -> 2.5 minor -> tie -> 3
    assert convert(5, "0.5", "USD", "EUR") == 3
    assert convert(-5, "0.5", "USD", "EUR") == -3


@pytest.mark.parametrize(
    "amount,rate,src,dst",
    [
        (0, "0", "USD", "USD"),  # zero rate invalid even for zero amount
        (100, 0.5, "USD", "EUR"),  # binary float rate
        (100, True, "USD", "EUR"),  # bool rate
        (100, "0", "USD", "EUR"),  # rate <= 0
        (100, "-1", "USD", "EUR"),
        (100, "NaN", "USD", "EUR"),  # non-finite
        (100, "Infinity", "USD", "EUR"),
        (100, "abc", "USD", "EUR"),  # malformed text
        (100, "1.5", "USD", "GBP"),  # unknown destination
        (100, "1.5", "GBP", "USD"),  # unknown source
        (10.5, "1.5", "USD", "EUR"),  # non-integer amount
        (True, "1.5", "USD", "EUR"),  # bool amount
    ],
)
def test_convert_rejects_invalid(amount, rate, src, dst):
    with pytest.raises(AmountError):
        convert(amount, rate, src, dst)


def test_convert_rate_ignored_currencies_still_validated():
    # Equal currencies must not bypass currency validation of a bad code
    with pytest.raises(AmountError):
        convert(0, "1", "USD", "usd")
