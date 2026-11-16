import pytest
from decimal import Decimal

from pricing.money import AmountError, allocate, convert, parse_amount


# spec: R1
def test_parse_usd_and_eur_exact_precision():
    assert parse_amount("1.23", "USD") == 123
    assert parse_amount("1.23", "EUR") == 123


# spec: R1
def test_parse_rejects_nonzero_excess_precision():
    with pytest.raises(AmountError):
        parse_amount("1.005", "USD")


# spec: R1
def test_parse_accepts_excess_trailing_zeroes():
    assert parse_amount("1.2300", "USD") == 123


# spec: R1
def test_parse_kwd_three_digit_boundary():
    assert parse_amount("1.234", "KWD") == 1234
    with pytest.raises(AmountError):
        parse_amount("1.2345", "KWD")


# spec: R1
def test_parse_jpy_zero_exponent_boundary():
    assert parse_amount("1.0", "JPY") == 1
    with pytest.raises(AmountError):
        parse_amount("1.5", "JPY")


# spec: R1
def test_parse_accepts_signs_and_decimal_forms():
    assert parse_amount("+.5") == 50
    assert parse_amount("-2.") == -200
    assert parse_amount("  +3.20  ") == 320


# spec: R1
def test_parse_rejects_exponent_empty_and_non_numeric_text():
    for text in ["", "1e2", "abc", ".", "--1"]:
        with pytest.raises(AmountError):
            parse_amount(text)


# spec: R1
def test_parse_rejects_unknown_currency():
    with pytest.raises(AmountError):
        parse_amount("1", "CAD")


# spec: R2
def test_allocate_proportional_largest_remainder():
    assert allocate(10, [1, 2, 3]) == [2, 3, 5]


# spec: R2
def test_allocate_ties_go_to_earlier_indices():
    assert allocate(2, [1, 1, 1]) == [1, 1, 0]


# spec: R2
def test_allocate_negative_amount_negates_shares():
    assert allocate(-10, [1, 1, 1]) == [-4, -3, -3]


# spec: R2
def test_allocate_zero_returns_zero_for_each_weight():
    assert allocate(0, [4, 0, 2]) == [0, 0, 0]


# spec: R2
def test_allocate_zero_weight_receives_no_share():
    assert allocate(5, [0, 2, 1]) == [0, 3, 2]


# spec: R2
def test_allocate_rejects_empty_weights():
    with pytest.raises(AmountError):
        allocate(1, [])


# spec: R2
def test_allocate_rejects_negative_weights():
    with pytest.raises(AmountError):
        allocate(1, [2, -1])


# spec: R2
def test_allocate_rejects_all_zero_weights():
    with pytest.raises(AmountError):
        allocate(1, [0, 0])


# spec: R3
def test_convert_same_currency_ignores_rate_value_after_validation():
    assert convert(37, Decimal("0.0001"), "USD", "USD") == 37


# spec: R3
def test_convert_rounds_half_even_and_scales_minor_units():
    assert convert(100, Decimal("1.5"), "USD", "JPY") == 2
    assert convert(300, Decimal("0.5"), "USD", "JPY") == 2
    assert convert(1, Decimal("0.5"), "USD", "EUR") == 0
    assert convert(3, Decimal("0.5"), "USD", "EUR") == 2


# spec: R3
def test_convert_handles_negative_ties_symmetrically():
    assert convert(-100, Decimal("1.5"), "USD", "JPY") == -2


# spec: R3
def test_convert_rejects_invalid_rates_and_currencies():
    for rate in [Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")]:
        with pytest.raises(AmountError):
            convert(1, rate, "USD", "EUR")
    with pytest.raises(AmountError):
        convert(1, Decimal("1"), "USD", "CAD")
    with pytest.raises(AmountError):
        convert(1, Decimal("1"), "CAD", "USD")
