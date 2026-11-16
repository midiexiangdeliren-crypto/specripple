from decimal import Decimal

from pricing import money


def _assert_amount_error(callable_obj, *args):
    try:
        callable_obj(*args)
    except money.AmountError:
        return
    raise AssertionError("AmountError was not raised")


# spec: R1 — precision is exact, never silently rounded
# spec: USD/EUR use 2 decimals; trailing zeros are accepted exactly

def test_parse_amount_accepts_exact_usd_and_eur_values():
    assert money.parse_amount("1.23", "USD") == 123
    assert money.parse_amount("1.2300", "USD") == 123
    assert money.parse_amount("1.23", "EUR") == 123


# spec: R1 — 1.005 is an error for USD/EUR

def test_parse_amount_rejects_excess_nonzero_usd_precision():
    _assert_amount_error(money.parse_amount, "1.005", "USD")
    _assert_amount_error(money.parse_amount, "1.005", "EUR")


# spec: R1 — KWD has 3 decimals; 1.2345 is an error

def test_parse_amount_enforces_kwd_precision():
    assert money.parse_amount("1.234", "KWD") == 1234
    assert money.parse_amount("1.2340", "KWD") == 1234
    _assert_amount_error(money.parse_amount, "1.2345", "KWD")


# spec: R1 — JPY has 0 decimals; 1.0 is allowed and 1.5 is an error

def test_parse_amount_enforces_jpy_precision():
    assert money.parse_amount("1", "JPY") == 1
    assert money.parse_amount("1.0", "JPY") == 1
    assert money.parse_amount("1.00", "JPY") == 1
    _assert_amount_error(money.parse_amount, "1.5", "JPY")


# spec: R1 — optional sign, digits, optional decimal point and digits, with at least one digit

def test_parse_amount_accepts_plain_decimal_signs():
    assert money.parse_amount("+1.20", "USD") == 120
    assert money.parse_amount("-1.20", "USD") == -120


# spec: R1 — exponent notation, empty strings and non-numeric text are AmountError

def test_parse_amount_rejects_non_plain_decimal_text():
    for text in ("1e2", "", "abc", ".", "+", "-"):
        _assert_amount_error(money.parse_amount, text, "USD")


# spec: R1 — unknown currencies remain an AmountError

def test_parse_amount_rejects_unknown_currency():
    _assert_amount_error(money.parse_amount, "1.00", "XXX")


# spec: format_amount keeps its current contract: no symbol and no grouping

def test_format_amount_has_no_symbol_or_grouping():
    formatted = money.format_amount(123456, "USD")
    assert formatted == "1234.56"
    assert "$" not in formatted
    assert "," not in formatted


# spec: R2 — result has the same length as weights and sums exactly to amount

def test_allocate_preserves_length_and_total():
    result = money.allocate(10, [1, 2, 3])
    assert len(result) == 3
    assert sum(result) == 10
    assert result == [2, 3, 5]


# spec: R2 — start from floors and hand out units by largest fractional parts

def test_allocate_uses_largest_remainders():
    assert money.allocate(8, [3, 2, 1]) == [4, 3, 1]


# spec: R2 — ties go to the earlier index

def test_allocate_breaks_remainder_ties_by_earlier_index():
    assert money.allocate(2, [1, 1, 1]) == [1, 1, 0]


# spec: R2 — amount == 0 returns a list of zeros

def test_allocate_zero_amount_returns_zeros():
    assert money.allocate(0, [2, 3, 5]) == [0, 0, 0]


# spec: R2 — negative amounts allocate abs(amount) and negate every share

def test_allocate_handles_negative_amounts():
    result = money.allocate(-10, [1, 2, 3])
    assert result == [-2, -3, -5]
    assert sum(result) == -10


# spec: R2 — an empty weight list, a negative weight, or all-zero weights raise AmountError

def test_allocate_rejects_invalid_weights():
    _assert_amount_error(money.allocate, 10, [])
    _assert_amount_error(money.allocate, 10, [1, -1, 2])
    _assert_amount_error(money.allocate, 10, [0, 0, 0])


# spec: R3 — exact value uses source and destination currency exponents

def test_convert_uses_minor_unit_exponents():
    assert money.convert(123, Decimal("1.1"), "USD", "EUR") == 135


# spec: R3 — exact value is rounded once to the nearest integer with ties to even

def test_convert_uses_half_even_rounding():
    assert money.convert(1, Decimal("50"), "USD", "JPY") == 0
    assert money.convert(3, Decimal("50"), "USD", "JPY") == 2


# spec: R3 — converting to the same currency returns amount unchanged

def test_convert_same_currency_returns_amount_unchanged():
    assert money.convert(-123, Decimal("7.25"), "USD", "USD") == -123


# spec: R3 — same-currency conversion still requires a usable rate

def test_convert_same_currency_rejects_invalid_rate():
    _assert_amount_error(money.convert, 123, Decimal("0"), "USD", "USD")
    _assert_amount_error(money.convert, 123, Decimal("-1"), "USD", "USD")
    _assert_amount_error(money.convert, 123, Decimal("NaN"), "USD", "USD")


# spec: R3 — a rate that is zero, negative, or NaN raises AmountError

def test_convert_rejects_invalid_rates():
    for rate in (Decimal("0"), Decimal("-0.01"), Decimal("NaN")):
        _assert_amount_error(money.convert, 100, rate, "USD", "EUR")


# spec: R3 — unknown currencies raise AmountError

def test_convert_rejects_unknown_currencies():
    _assert_amount_error(money.convert, 100, Decimal("1"), "XXX", "USD")
    _assert_amount_error(money.convert, 100, Decimal("1"), "USD", "XXX")
