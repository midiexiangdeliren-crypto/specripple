from decimal import Decimal

import pytest

from pricing.discounts import DiscountError, Rule, apply_rules


def test_percent_discount():
    final, entries = apply_rules(1000, [Rule("percent", Decimal("10"), code="P")])
    assert final == 900
    assert entries == [("P", 100)]


def test_fixed_discount_cannot_go_below_zero():
    final, entries = apply_rules(300, [Rule("fixed", Decimal("500"), code="F")])
    assert final == 0
    assert entries == [("F", 300)]


# US1
def test_single_percent_rule():
    assert apply_rules(10000, [Rule("percent", Decimal("15"), code="P15")]) == (
        8500,
        [("P15", 1500)],
    )


def test_single_fixed_rule():
    assert apply_rules(10000, [Rule("fixed", Decimal("2500"), code="F")]) == (
        7500,
        [("F", 2500)],
    )


def test_empty_rules():
    assert apply_rules(500, []) == (500, [])


def test_percent_rounding_half_up():
    assert apply_rules(10033, [Rule("percent", Decimal("15"), code="P15")]) == (
        8528,
        [("P15", 1505)],
    )


# US2
def test_cap_limits_discount():
    assert apply_rules(10000, [Rule("percent", Decimal("50"), cap=3000, code="HALF")]) == (
        7000,
        [("HALF", 3000)],
    )


def test_cap_below_raw_has_no_effect():
    assert apply_rules(10000, [Rule("percent", Decimal("15"), cap=5000, code="P")]) == (
        8500,
        [("P", 1500)],
    )


def test_multiple_rules_capped_independently():
    rules = [
        Rule("percent", Decimal("50"), cap=3000, code="A"),
        Rule("fixed", Decimal("6000"), cap=2000, code="B"),
    ]
    assert apply_rules(10000, rules) == (5000, [("A", 3000), ("B", 2000)])


def test_zero_cap_is_valid():
    assert apply_rules(10000, [Rule("percent", Decimal("50"), cap=0, code="HALF")]) == (
        10000,
        [("HALF", 0)],
    )


# US3
def test_strict_supplied_order():
    rules = [Rule("fixed", Decimal("2500"), code="A"), Rule("fixed", Decimal("2500"), code="B")]
    assert apply_rules(10000, rules) == (5000, [("A", 2500), ("B", 2500)])


def test_each_rule_against_remaining_amount():
    rules = [Rule("percent", Decimal("50"), code="A"), Rule("percent", Decimal("50"), code="B")]
    assert apply_rules(1000, rules) == (250, [("A", 500), ("B", 250)])


def test_early_stop_at_zero():
    rules = [Rule("fixed", Decimal("200"), code="A"), Rule("fixed", Decimal("200"), code="B")]
    assert apply_rules(300, rules) == (0, [("A", 200), ("B", 100)])
    later = Rule("fixed", Decimal("100"), code="C")
    rules2 = [Rule("fixed", Decimal("200"), code="A"), Rule("fixed", Decimal("100"), code="B"), later]
    assert apply_rules(300, rules2) == (0, [("A", 200), ("B", 100)])


# US4
def test_unknown_kind_rejected():
    with pytest.raises(DiscountError):
        apply_rules(500, [Rule("absolute", Decimal("10"), code="X")])


def test_negative_percent_value_rejected():
    with pytest.raises(DiscountError):
        apply_rules(500, [Rule("percent", Decimal("-10"), code="X")])


def test_non_whole_fixed_value_rejected():
    with pytest.raises(DiscountError):
        apply_rules(500, [Rule("fixed", Decimal("10.5"), code="X")])


def test_negative_cap_rejected():
    with pytest.raises(DiscountError):
        apply_rules(500, [Rule("fixed", Decimal("10"), cap=-1, code="X")])


def test_non_int_cap_rejected():
    with pytest.raises(DiscountError):
        apply_rules(500, [Rule("fixed", Decimal("10"), cap=1.5, code="X")])
    with pytest.raises(DiscountError):
        apply_rules(500, [Rule("fixed", Decimal("10"), cap=True, code="X")])


def test_invalid_rule_after_valid_produces_no_result():
    rules = [Rule("fixed", Decimal("100"), code="OK"), Rule("percent", Decimal("-5"), code="BAD")]
    with pytest.raises(DiscountError):
        apply_rules(500, rules)


# Contract examples / determinism
def test_determinism():
    rules = [Rule("percent", Decimal("15"), cap=1200, code="P")]
    assert apply_rules(10033, rules) == apply_rules(10033, rules)


def test_percent_over_100_floors_at_zero():
    assert apply_rules(500, [Rule("percent", Decimal("150"), code="P")]) == (0, [("P", 500)])
