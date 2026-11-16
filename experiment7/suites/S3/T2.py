import pytest

from pricing.discounts import DiscountError, Rule, apply_rules


def make_rule(code, kind, value, cap=None):
    return Rule(code=code, kind=kind, value=value, cap=cap)


# spec: R1 — order is the declared order

def test_rules_are_applied_in_declared_order():
    fixed_then_percent = apply_rules(
        1000,
        [
            make_rule("fixed", "fixed", 150),
            make_rule("percent", "percent", 10),
        ],
    )
    percent_then_fixed = apply_rules(
        1000,
        [
            make_rule("percent", "percent", 10),
            make_rule("fixed", "fixed", 150),
        ],
    )

    assert fixed_then_percent == (765, [("fixed", 150), ("percent", 85)])
    assert percent_then_fixed == (750, [("percent", 100), ("fixed", 150)])


# spec: R2 — For each rule, the discount is computed against the current amount

def test_each_percentage_uses_the_current_amount():
    assert apply_rules(
        1000,
        [
            make_rule("first", "percent", 10),
            make_rule("second", "percent", 10),
        ],
    ) == (810, [("first", 100), ("second", 90)])


# spec: R2 — percent: value must be between 0 and 100 inclusive

def test_zero_percent_is_allowed_and_returns_a_zero_discount_entry():
    assert apply_rules(250, [make_rule("none", "percent", 0)]) == (
        250,
        [("none", 0)],
    )


# spec: R2 — percent: value must be between 0 and 100 inclusive

def test_one_hundred_percent_is_allowed():
    assert apply_rules(250, [make_rule("all", "percent", 100)]) == (
        0,
        [("all", 250)],
    )


# spec: R2 — The discount is round_half_up(current * value / 100)

def test_percentage_rounding_is_half_up():
    assert apply_rules(5, [make_rule("half", "percent", 10)]) == (
        4,
        [("half", 1)],
    )


# spec: R2 — fixed: value must be a non-negative whole number of minor units

def test_fixed_discount_is_applied_in_minor_units():
    assert apply_rules(500, [make_rule("fixed", "fixed", 125)]) == (
        375,
        [("fixed", 125)],
    )


# spec: R2 — cap, when not None, is a non-negative whole number of minor units and limits the discount

def test_cap_limits_a_percentage_discount():
    assert apply_rules(1000, [make_rule("capped", "percent", 50, cap=100)]) == (
        900,
        [("capped", 100)],
    )


# spec: R2 — cap, when not None, is a non-negative whole number of minor units and limits the discount

def test_cap_limits_a_fixed_discount():
    assert apply_rules(1000, [make_rule("capped", "fixed", 300, cap=125)]) == (
        875,
        [("capped", 125)],
    )


# spec: R2 — A discount never exceeds the current amount; the current amount never goes below zero

def test_discount_is_clamped_to_the_current_amount():
    assert apply_rules(100, [make_rule("too-large", "fixed", 250)]) == (
        0,
        [("too-large", 100)],
    )


# spec: R2 — A discount never exceeds the current amount; the current amount never goes below zero

def test_percentage_discount_cannot_exceed_the_current_amount():
    assert apply_rules(100, [make_rule("large", "percent", 100)]) == (
        0,
        [("large", 100)],
    )


# spec: R3 — When the current amount becomes zero, application stops

def test_zero_amount_stops_before_later_rules_are_evaluated():
    rules = [
        make_rule("exhaust", "fixed", 100),
        make_rule("invalid-later", "unknown", 1),
    ]

    assert apply_rules(100, rules) == (0, [("exhaust", 100)])


# spec: R3 — Entries for rules that were applied, including a zero discount, are returned

def test_zero_discount_entries_are_returned_in_application_order():
    assert apply_rules(
        300,
        [
            make_rule("zero-fixed", "fixed", 0),
            make_rule("zero-percent", "percent", 0),
            make_rule("small", "fixed", 50),
        ],
    ) == (250, [("zero-fixed", 0), ("zero-percent", 0), ("small", 50)])


# spec: R4 — An empty rule list returns the starting amount and an empty entry list

def test_empty_rule_list_returns_the_starting_amount_and_no_entries():
    assert apply_rules(275, []) == (275, [])


# spec: R4 — DiscountError is raised for an unknown kind

def test_unknown_kind_raises_discount_error():
    with pytest.raises(DiscountError):
        apply_rules(100, [make_rule("bad", "unknown", 10)])


# spec: R4 — DiscountError is raised for a percentage outside 0..100
@pytest.mark.parametrize("value", [-1, 101])
def test_percentage_outside_the_inclusive_range_raises_discount_error(value):
    with pytest.raises(DiscountError):
        apply_rules(100, [make_rule("bad", "percent", value)])


# spec: R4 — DiscountError is raised for a negative fixed value

def test_negative_fixed_value_raises_discount_error():
    with pytest.raises(DiscountError):
        apply_rules(100, [make_rule("bad", "fixed", -1)])


# spec: R4 — DiscountError is raised for a fixed value that is not a whole number

def test_non_whole_fixed_value_raises_discount_error():
    with pytest.raises(DiscountError):
        apply_rules(100, [make_rule("bad", "fixed", 1.5)])


# spec: R4 — DiscountError is raised for a negative cap

def test_negative_cap_raises_discount_error():
    with pytest.raises(DiscountError):
        apply_rules(100, [make_rule("bad", "fixed", 10, cap=-1)])


# spec: R2 — cap, when not None, is a non-negative whole number of minor units

def test_non_whole_cap_raises_discount_error():
    with pytest.raises(DiscountError):
        apply_rules(100, [make_rule("bad", "fixed", 10, cap=1.5)])


# spec: R4 — DiscountError is raised for a negative starting amount

def test_negative_starting_amount_raises_discount_error():
    with pytest.raises(DiscountError):
        apply_rules(-1, [])
