"""S2 additions for T2: declared order, caps and zero-stop, all stated in the spec."""

from decimal import Decimal

import pytest

from pricing.discounts import DiscountError, Rule, apply_rules


def test_declared_order_changes_the_result():
    fixed_first = apply_rules(
        1000, [Rule("fixed", Decimal(100)), Rule("percent", Decimal(10))]
    )
    percent_first = apply_rules(
        1000, [Rule("percent", Decimal(10)), Rule("fixed", Decimal(100))]
    )
    assert fixed_first[0] == 810
    assert percent_first[0] == 800


def test_cap_limits_the_rule():
    assert apply_rules(1000, [Rule("percent", Decimal(50), cap=100)])[0] == 900


def test_stops_when_amount_reaches_zero():
    amount, entries = apply_rules(
        100,
        [Rule("fixed", Decimal(100), code="A"), Rule("fixed", Decimal(50), code="B")],
    )
    assert amount == 0
    assert entries == [("A", 100)]


def test_invalid_rules_are_errors():
    bad = [
        Rule("bogus", Decimal(1)),
        Rule("percent", Decimal(101)),
        Rule("fixed", Decimal(-1)),
        Rule("fixed", Decimal(1), cap=1.5),
    ]
    for rule in bad:
        with pytest.raises(DiscountError):
            apply_rules(1000, [rule])
    with pytest.raises(DiscountError):
        apply_rules(-1, [])
