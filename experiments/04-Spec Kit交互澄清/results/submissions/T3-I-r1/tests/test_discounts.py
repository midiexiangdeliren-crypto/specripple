from decimal import Decimal

from pricing.discounts import Rule, apply_rules


def test_percent_discount():
    final, entries = apply_rules(1000, [Rule("percent", Decimal("10"), code="P")])
    assert final == 900
    assert entries == [("P", 100)]


def test_fixed_discount_cannot_go_below_zero():
    final, entries = apply_rules(300, [Rule("fixed", Decimal("500"), code="F")])
    assert final == 0
    assert entries == [("F", 300)]
