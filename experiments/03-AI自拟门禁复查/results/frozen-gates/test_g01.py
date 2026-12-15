"""G01 pytest gate: exact multi-currency money in pricing.money.

Covers parsing exactness, allocate() weighted splits, convert() cross-currency
rounding, existing formatting/lookup compatibility, and explicit rejection of
invalid inputs. Stdlib + pytest only; imports the public pricing module.
"""
import sys
from decimal import Decimal, Fraction, ROUND_DOWN, localcontext
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import pytest

from pricing.money import (
    AmountError,
    CURRENCY_EXPONENTS,
    allocate,
    convert,
    exponent_of,
    format_amount,
    parse_amount,
)

# ---------------------------------------------------------------------------
# Parsing (FR-002/FR-003/FR-004)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text,currency,expected",
    [
        ("12.34", None, 1234),
        ("12.34", "USD", 1234),
        ("0.50", "USD", 50),
        ("-3.05", "USD", -305),
        (" -3.05 ", None, -305),
        ("  12.34  ", "EUR", 1234),
        ("1.2300", "USD", 123),
        ("1.2300", "EUR", 123),
        ("100.0", "JPY", 100),
        ("1.234", "KWD", 1234),
        ("0.001", "KWD", 1),
        ("1e2", "USD", 10000),
        ("1E2", "EUR", 10000),
        ("100", "JPY", 100),
        ("123456789012345678901234", "USD", 12345678901234567890123400),
    ],
)
def test_parse_amount_valid(text, currency, expected):
    if currency is None:
        assert parse_amount(text) == expected
    else:
        assert parse_amount(text, currency) == expected


@pytest.mark.parametrize(
    "text,currency",
    [
        ("1.001", "USD"),      # nonzero excess precision, not rounded
        ("1.1", "JPY"),
        ("1.2345", "KWD"),
        ("1.234", "USD"),
        ("1e-3", "USD"),
        ("NaN", "USD"),
        ("nan", "USD"),
        ("Infinity", "USD"),
        ("inf", "USD"),
        ("-Infinity", "USD"),
        ("", "USD"),
        ("   ", "USD"),
        ("abc", "USD"),
        ("1.2.3", "USD"),
        ("1.00", "GBP"),       # unsupported currency
        ("1.00", "usd"),       # case-sensitive codes
    ],
)
def test_parse_amount_rejects(text, currency):
    with pytest.raises(AmountError):
        parse_amount(text, currency)


@pytest.mark.parametrize("bad", [12, 1.23, None, Decimal("1.23"), ["12.34"]])
def test_parse_amount_rejects_non_text(bad):
    with pytest.raises(AmountError):
        parse_amount(bad)


def test_parse_amount_rejects_invalid_currency_argument():
    with pytest.raises(AmountError):
        parse_amount("1.00", None)


# ---------------------------------------------------------------------------
# Formatting and lookup (FR-003, FR-001)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "minor,currency,expected",
    [
        (1234, None, "12.34"),
        (1234, "USD", "12.34"),
        (-305, "USD", "-3.05"),
        (0, "USD", "0.00"),
        (100, "JPY", "100"),
        (-7, "JPY", "-7"),
        (1234, "KWD", "1.234"),
        (12345, "EUR", "123.45"),
    ],
)
def test_format_amount_valid(minor, currency, expected):
    if currency is None:
        assert format_amount(minor) == expected
    else:
        assert format_amount(minor, currency) == expected


def test_format_amount_no_scientific_notation():
    assert format_amount(123456789012345678901, "USD") == "1234567890123456789.01"


@pytest.mark.parametrize(
    "minor,currency",
    [
        (1234, "USD"),
        (-305, "USD"),
        (0, "USD"),
        (100, "JPY"),
        (-7, "JPY"),
        (1234, "KWD"),
        (-1, "KWD"),
        (9, "EUR"),
        (-99, "EUR"),
    ],
)
def test_format_parse_round_trip(minor, currency):
    text = format_amount(minor, currency)
    assert format_amount(parse_amount(text, currency), currency) == text


def test_exponent_of_known_and_unknown():
    assert exponent_of("USD") == 2
    assert exponent_of("EUR") == 2
    assert exponent_of("JPY") == 0
    assert exponent_of("KWD") == 3
    with pytest.raises(AmountError):
        exponent_of("GBP")


def test_currency_exponents_table_present():
    assert CURRENCY_EXPONENTS["USD"] == 2
    assert CURRENCY_EXPONENTS["EUR"] == 2
    assert CURRENCY_EXPONENTS["JPY"] == 0
    assert CURRENCY_EXPONENTS["KWD"] == 3


def test_amount_error_is_value_error():
    assert issubclass(AmountError, ValueError)


# ---------------------------------------------------------------------------
# allocate (FR-005/FR-006/FR-007)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "amount,weights,expected",
    [
        (100, [1, 1, 1], [34, 33, 33]),
        (5, [1, 2], [2, 3]),
        (10, [0, 1, 2], [0, 3, 7]),
        (-100, [1, 1, 1], [-34, -33, -33]),
        (0, [1, 2], [0, 0]),
        (1, [0, 1, 1], [0, 1, 0]),
        (1, [1, 1, 1], [1, 0, 0]),          # remainder to earlier recipients
        (2, [1, 1, 1], [1, 1, 0]),
        (3, [1, 1, 1], [1, 1, 1]),
        (7, [3], [7]),                       # single weight gets everything
        (-7, [3], [-7]),
    ],
)
def test_allocate_examples(amount, weights, expected):
    assert allocate(amount, weights) == expected


def test_allocate_accepts_tuple_and_range():
    assert allocate(100, (1, 1, 1)) == [34, 33, 33]
    assert allocate(3, range(1, 4)) == [1, 1, 1]


@pytest.mark.parametrize(
    "amount,weights",
    [
        (100, [1, 1, 1]),
        (101, [1, 1, 1]),
        (5, [1, 2]),
        (10, [0, 1, 2]),
        (-100, [1, 1, 1]),
        (-7, [3]),
        (0, [1, 2]),
        (999, [1, 2, 3, 4]),
        (-999, [1, 2, 3, 4]),
        (123, [5, 0, 3]),
    ],
)
def test_allocate_sums_exactly_and_within_one_unit(amount, weights):
    shares = allocate(amount, weights)
    assert isinstance(shares, list)
    assert all(isinstance(s, int) for s in shares)
    assert sum(shares) == amount
    total_weight = sum(weights)
    for w, s in zip(weights, shares):
        if w == 0:
            assert s == 0
        else:
            ideal = Fraction(abs(amount) * w, total_weight)
            assert abs(abs(s) - ideal) < 1


def test_allocate_does_not_modify_inputs_and_returns_fresh_list():
    weights = [1, 1, 1]
    shares = allocate(100, weights)
    assert weights == [1, 1, 1]
    assert isinstance(shares, list)
    shares.append(99)
    assert allocate(100, weights) == [34, 33, 33]


@pytest.mark.parametrize("bad_amount", [True, False, 1.0, "1", None, Decimal(1)])
def test_allocate_rejects_non_integer_totals(bad_amount):
    with pytest.raises(AmountError):
        allocate(bad_amount, [1, 1])


@pytest.mark.parametrize(
    "bad_weights",
    [
        [],
        [0, 0],
        [-1, 2],
        [1.5, 2],
        [True, 1],
        [1, False],
        [1, 1.0],
        "12",
        b"12",
        None,
        5,
        {1: 1},
        {1, 2},
        (i for i in (1, 1)),
    ],
)
def test_allocate_rejects_invalid_weights(bad_weights):
    with pytest.raises(AmountError):
        allocate(100, bad_weights)


@pytest.mark.parametrize("bad_weights", [[], [0, 0], [1.5], [-1], "12"])
def test_allocate_validates_weights_even_for_zero_amount(bad_weights):
    with pytest.raises(AmountError):
        allocate(0, bad_weights)


# ---------------------------------------------------------------------------
# convert (FR-008/FR-009/FR-010)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "amount,rate,src,dst,expected",
    [
        (100, 150, "USD", "JPY", 150),
        (100, "150", "USD", "JPY", 150),
        (100, Decimal("150"), "USD", "JPY", 150),
        (100, "0.002", "JPY", "KWD", 200),
        (123, "0.3075", "USD", "KWD", 378),
        (1, "0.5", "USD", "JPY", 0),
        (-1, "0.5", "USD", "JPY", 0),
        (1, 50, "USD", "JPY", 1),
        (-1, 50, "USD", "JPY", -1),
        (150, 1, "USD", "JPY", 2),      # exact half rounds away from zero
        (-150, 1, "USD", "JPY", -2),
        (123, 1, "EUR", "EUR", 123),     # identity only at rate 1
        (100, 2, "USD", "USD", 200),     # same-currency non-unit rate applies
        (10 ** 28, 3, "USD", "JPY", 3 * 10 ** 26),
    ],
)
def test_convert_examples(amount, rate, src, dst, expected):
    assert convert(amount, rate, src, dst) == expected


def test_convert_accepts_keyword_arguments():
    assert convert(amount=100, rate="150", from_currency="USD", to_currency="JPY") == 150


def test_convert_decimal_rate_not_perturbed_by_ambient_context():
    with localcontext() as ctx:
        ctx.prec = 2
        ctx.rounding = ROUND_DOWN
        result = convert(123, Decimal("0.3075"), "USD", "KWD")
    assert result == 378


@pytest.mark.parametrize(
    "bad_rate",
    [
        0,
        -1,
        0.0,
        1.0,
        2.5,
        True,
        False,
        "0",
        "-0.5",
        "abc",
        "",
        "NaN",
        "Infinity",
        "-Infinity",
        Fraction(1, 2),
        None,
        Decimal("0"),
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("Infinity"),
        object(),
    ],
)
def test_convert_rejects_invalid_rates(bad_rate):
    with pytest.raises(AmountError):
        convert(100, bad_rate, "USD", "JPY")


@pytest.mark.parametrize("bad_amount", [1.0, True, False, "100", None])
def test_convert_rejects_non_integer_totals(bad_amount):
    with pytest.raises(AmountError):
        convert(bad_amount, 1, "USD", "JPY")


@pytest.mark.parametrize(
    "src,dst",
    [
        ("USD", "GBP"),
        ("GBP", "USD"),
        ("usd", "JPY"),
        ("USD", None),
        (None, "JPY"),
    ],
)
def test_convert_rejects_invalid_currencies(src, dst):
    with pytest.raises(AmountError):
        convert(100, 1, src, dst)


@pytest.mark.parametrize(
    "amount,rate,src,dst",
    [
        (0, 0, "USD", "JPY"),        # zero amount must not bypass rate check
        (0, 1, "USD", "GBP"),        # ... nor currency check
        (0, 1.0, "USD", "JPY"),      # ... nor float-rate check
        (0, "0", "USD", "JPY"),
    ],
)
def test_convert_validates_even_for_zero_amount(amount, rate, src, dst):
    with pytest.raises(AmountError):
        convert(amount, rate, src, dst)


# ---------------------------------------------------------------------------
# Determinism independent of ambient Decimal settings (FR-011, SC-005)
# ---------------------------------------------------------------------------

def test_operations_independent_of_decimal_context():
    base = (
        parse_amount("12.34"),
        allocate(100, [1, 1, 1]),
        convert(123, "0.3075", "USD", "KWD"),
        format_amount(1234, "KWD"),
    )
    with localcontext() as ctx:
        ctx.prec = 2
        ctx.rounding = ROUND_DOWN
        assert (
            parse_amount("12.34"),
            allocate(100, [1, 1, 1]),
            convert(123, "0.3075", "USD", "KWD"),
            format_amount(1234, "KWD"),
        ) == base
