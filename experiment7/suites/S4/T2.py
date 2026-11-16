from decimal import Decimal

import pytest

from pricing.discounts import DiscountError, Rule, apply_rules


# spec: R1
def test_fixed_and_percent_follow_declared_order():
    fixed = Rule("fixed", Decimal("100"), code="Z")
    percent = Rule("percent", Decimal("10"), code="A")
    assert apply_rules(1000, [fixed, percent]) == (810, [("Z", 100), ("A", 90)])
    assert apply_rules(1000, [percent, fixed]) == (800, [("A", 100), ("Z", 100)])


# spec: R2
def test_each_percentage_uses_remaining_amount():
    rules = [Rule("percent", Decimal("50"), code="first"),
             Rule("percent", Decimal("50"), code="second")]
    assert apply_rules(100, rules) == (25, [("first", 50), ("second", 25)])


# spec: R2
@pytest.mark.parametrize("percent, discount", [("49.999", 0), ("50", 1), ("50.001", 1)])
def test_rounding_boundary_at_half_minor_unit(percent, discount):
    assert apply_rules(1, [Rule("percent", Decimal(percent), code="P")]) == (
        1 - discount, [("P", discount)]
    )


# spec: R2
@pytest.mark.parametrize("amount, discount", [(5, 1), (15, 2), (25, 3)])
def test_half_up_rounding_does_not_use_even_ties(amount, discount):
    assert apply_rules(amount, [Rule("percent", Decimal("10"))]) == (
        amount - discount, [("", discount)]
    )


# spec: R2
@pytest.mark.parametrize("percent, discount", [("0", 0), ("0.01", 1), ("99.99", 9999), ("100", 10000)])
def test_percentage_inclusive_endpoints_and_fractional_values(percent, discount):
    assert apply_rules(10000, [Rule("percent", Decimal(percent))]) == (
        10000 - discount, [("", discount)]
    )


# spec: R2
@pytest.mark.parametrize("value, discount", [("0", 0), ("1", 1), ("99", 99), ("100", 100), ("101", 100), ("3.000", 3)])
def test_fixed_whole_values_and_current_amount_boundary(value, discount):
    assert apply_rules(100, [Rule("fixed", Decimal(value))]) == (
        100 - discount, [("", discount)]
    )


# spec: R2
@pytest.mark.parametrize("kind, value", [("percent", "50"), ("fixed", "50")])
@pytest.mark.parametrize("cap, discount", [(None, 50), (0, 0), (49, 49), (50, 50), (51, 50)])
def test_caps_below_equal_and_above_computed_discount(kind, value, cap, discount):
    assert apply_rules(100, [Rule(kind, Decimal(value), cap=cap)]) == (
        100 - discount, [("", discount)]
    )


# spec: R2
def test_cap_applies_to_discount_not_percentage_rate():
    assert apply_rules(1000, [Rule("percent", Decimal("50"), cap=40)]) == (
        960, [("", 40)]
    )


# spec: R2
def test_cap_does_not_replace_current_amount_limit():
    assert apply_rules(30, [Rule("fixed", Decimal("100"), cap=50)]) == (
        0, [("", 30)]
    )


# spec: R2
def test_whole_decimal_cap_is_accepted():
    assert apply_rules(100, [Rule("fixed", Decimal("50"), cap=Decimal("12.00"))]) == (
        88, [("", 12)]
    )


# spec: R3
def test_zero_discounts_are_recorded_and_do_not_stop_processing():
    rules = [Rule("percent", Decimal("0"), code="percent-zero"),
             Rule("fixed", Decimal("0"), code="fixed-zero"),
             Rule("fixed", Decimal("10"), cap=0, code="capped-zero"),
             Rule("percent", Decimal("1"), code="rounded-zero"),
             Rule("fixed", Decimal("1"), code="last")]
    assert apply_rules(10, rules) == (
        9, [("percent-zero", 0), ("fixed-zero", 0), ("capped-zero", 0),
            ("rounded-zero", 0), ("last", 1)]
    )


# spec: R3
@pytest.mark.parametrize("kind, value", [("fixed", "10"), ("fixed", "11"), ("percent", "100")])
def test_exhaustion_skips_later_invalid_rule(kind, value):
    rules = [Rule(kind, Decimal(value), code="done"), Rule("unknown", Decimal("1"))]
    assert apply_rules(10, rules) == (0, [("done", 10)])


# spec: R3
def test_rounding_to_full_amount_stops_processing():
    rules = [Rule("percent", Decimal("50"), code="half"), Rule("fixed", Decimal("-1"))]
    assert apply_rules(1, rules) == (0, [("half", 1)])


# spec: R3
def test_initial_zero_skips_all_rule_validation():
    rules = [Rule("unknown", Decimal("-1"), cap=-1)]
    assert apply_rules(0, rules) == (0, [])


# spec: R1
def test_duplicate_and_empty_codes_preserve_entry_order():
    rules = [Rule("fixed", Decimal("1"), code="same"),
             Rule("fixed", Decimal("2"), code="same"),
             Rule("fixed", Decimal("3"))]
    assert apply_rules(10, rules) == (4, [("same", 1), ("same", 2), ("", 3)])


# spec: R4
def test_empty_rule_list_preserves_starting_amount():
    assert apply_rules(123, []) == (123, [])


# spec: R4
@pytest.mark.parametrize("rules", [[], [Rule("fixed", Decimal("0"))]])
def test_negative_starting_amount_is_rejected_before_processing(rules):
    with pytest.raises(DiscountError):
        apply_rules(-1, rules)


# spec: R4
@pytest.mark.parametrize("kind", ["unknown", "Percent", "FIXED", ""])
def test_unknown_rule_kinds_are_rejected(kind):
    with pytest.raises(DiscountError):
        apply_rules(100, [Rule(kind, Decimal("1"))])


# spec: R4
@pytest.mark.parametrize("value", ["-0.001", "100.001", "NaN", "sNaN", "Infinity", "-Infinity"])
def test_invalid_percentage_numeric_values_are_rejected(value):
    with pytest.raises(DiscountError):
        apply_rules(100, [Rule("percent", Decimal(value))])


# spec: R4
@pytest.mark.parametrize("kind", ["percent", "fixed"])
@pytest.mark.parametrize("value", [None, object()])
def test_unconvertible_rule_values_raise_discount_error(kind, value):
    with pytest.raises(DiscountError):
        apply_rules(100, [Rule(kind, value)])


# spec: R4
@pytest.mark.parametrize("value", ["-1", "-0.001", "0.001", "1.5", "NaN", "sNaN", "Infinity", "-Infinity"])
def test_invalid_fixed_numeric_values_are_rejected(value):
    with pytest.raises(DiscountError):
        apply_rules(100, [Rule("fixed", Decimal(value))])


# spec: R4
@pytest.mark.parametrize("kind", ["percent", "fixed"])
@pytest.mark.parametrize("cap", [Decimal("-0.001"), -1, Decimal("0.001"), Decimal("NaN"), Decimal("sNaN"), Decimal("Infinity"), object()])
def test_invalid_caps_are_rejected_for_both_rule_kinds(kind, cap):
    with pytest.raises(DiscountError):
        apply_rules(100, [Rule(kind, Decimal("1"), cap=cap)])


# spec: R4
def test_zero_computed_discount_does_not_bypass_cap_validation():
    with pytest.raises(DiscountError):
        apply_rules(100, [Rule("percent", Decimal("0"), cap=-1)])


# spec: R4
def test_invalid_later_rule_is_not_silently_skipped_with_positive_balance():
    rules = [Rule("fixed", Decimal("99")), Rule("unknown", Decimal("1"))]
    with pytest.raises(DiscountError):
        apply_rules(100, rules)
