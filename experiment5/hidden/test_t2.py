"""Reviewer-held acceptance for T2. Not part of the agent's repository."""

from decimal import Decimal

import pytest

from pricing.discounts import DiscountError, Rule, apply_rules


def test_declared_order_matters_percent_then_fixed():
    final, entries = apply_rules(
        1000,
        [Rule("percent", Decimal("10"), code="P"), Rule("fixed", Decimal("500"), code="F")],
    )
    assert final == 400
    assert entries == [("P", 100), ("F", 500)]


def test_declared_order_matters_fixed_then_percent():
    final, entries = apply_rules(
        1000,
        [Rule("fixed", Decimal("500"), code="F"), Rule("percent", Decimal("10"), code="P")],
    )
    assert final == 450
    assert entries == [("F", 500), ("P", 50)]


def test_cap_limits_a_percentage():
    final, entries = apply_rules(1000, [Rule("percent", Decimal("50"), cap=300, code="P")])
    assert final == 700
    assert entries == [("P", 300)]


def test_cap_limits_a_fixed_discount():
    final, entries = apply_rules(1000, [Rule("fixed", Decimal("800"), cap=250, code="F")])
    assert final == 750
    assert entries == [("F", 250)]


def test_zero_cap_allows_a_zero_discount():
    final, entries = apply_rules(1000, [Rule("percent", Decimal("10"), cap=0, code="P")])
    assert final == 1000
    assert entries == [("P", 0)]


def test_stop_when_amount_reaches_zero():
    final, entries = apply_rules(
        1000,
        [
            Rule("percent", Decimal("100"), code="P"),
            Rule("fixed", Decimal("10"), code="F"),
        ],
    )
    assert final == 0
    assert entries == [("P", 1000)]


def test_percentages_round_half_up():
    final, entries = apply_rules(50, [Rule("percent", Decimal("5"), code="P")])
    assert final == 47
    assert entries == [("P", 3)]


def test_empty_rules():
    assert apply_rules(1234, []) == (1234, [])


@pytest.mark.parametrize(
    "rule",
    [
        Rule("bogus", Decimal("1")),
        Rule("percent", Decimal("101")),
        Rule("percent", Decimal("-1")),
        Rule("fixed", Decimal("-5")),
        Rule("fixed", Decimal("1.5")),
        Rule("percent", Decimal("10"), cap=-1),
    ],
)
def test_invalid_rules_raise(rule):
    with pytest.raises(DiscountError):
        apply_rules(1000, [rule])


def test_negative_starting_amount_raises():
    with pytest.raises(DiscountError):
        apply_rules(-1, [Rule("fixed", Decimal("5"))])
