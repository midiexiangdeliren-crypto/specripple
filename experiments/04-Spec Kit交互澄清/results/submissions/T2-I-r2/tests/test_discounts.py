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


# --- US1: single capped rule ---


def test_single_capped_percent_rule():
    # US1.1: 10000, 20% cap 1000 -> discount capped at 1000, final 9000
    final, entries = apply_rules(10000, [Rule("percent", Decimal("20"), cap=1000, code="A")])
    assert final == 9000
    assert entries == [("A", 1000)]


def test_single_rule_below_cap():
    # US1.2: 10000, 20% cap 5000 -> raw discount 2000, final 8000
    final, entries = apply_rules(10000, [Rule("percent", Decimal("20"), cap=5000, code="A")])
    assert final == 8000
    assert entries == [("A", 2000)]


def test_uncapped_rule_applies_full_raw_discount():
    # US1.3: no cap -> full raw discount
    final, entries = apply_rules(10000, [Rule("percent", Decimal("20"), code="A")])
    assert final == 8000
    assert entries == [("A", 2000)]


def test_fixed_rule_taken_exactly():
    final, entries = apply_rules(10000, [Rule("fixed", Decimal("1500"), cap=2000, code="F")])
    assert final == 8500
    assert entries == [("F", 1500)]


def test_cap_equal_to_raw_discount_applies_in_full():
    final, entries = apply_rules(10000, [Rule("percent", Decimal("20"), cap=2000, code="A")])
    assert final == 8000
    assert entries == [("A", 2000)]


def test_zero_cap_reports_zero():
    final, entries = apply_rules(10000, [Rule("percent", Decimal("20"), cap=0, code="A")])
    assert final == 10000
    assert entries == [("A", 0)]


def test_discount_bounded_by_remaining_amount():
    final, entries = apply_rules(300, [Rule("percent", Decimal("80"), code="A")])
    assert final == 60
    assert entries == [("A", 240)]
    final, entries = apply_rules(300, [Rule("fixed", Decimal("500"), code="F")])
    assert final == 0
    assert entries == [("F", 300)]


# --- US2: strict order, multiple rules ---


def test_strict_order_two_rules():
    # US2.1: 10000, A 10% cap 500, then B 10% uncapped -> 500, 950; final 8550
    final, entries = apply_rules(
        10000,
        [Rule("percent", Decimal("10"), cap=500, code="A"), Rule("percent", Decimal("10"), code="B")],
    )
    assert entries == [("A", 500), ("B", 950)]
    assert final == 8550


def test_order_sensitivity_reversed():
    # US2.2: same rules reversed -> B 10% uncapped takes 1000, A 10% cap 500 takes 500
    final, entries = apply_rules(
        10000,
        [Rule("percent", Decimal("10"), code="B"), Rule("percent", Decimal("10"), cap=500, code="A")],
    )
    assert entries == [("B", 1000), ("A", 500)]
    assert final == 8500


def test_empty_rules():
    assert apply_rules(10000, []) == (10000, [])


def test_duplicate_rules_each_applied_in_position():
    rules = [Rule("percent", Decimal("10"), cap=500, code="A"), Rule("percent", Decimal("10"), cap=500, code="A")]
    final, entries = apply_rules(10000, rules)
    assert entries == [("A", 500), ("A", 500)]
    assert final == 9000


def test_rounding_half_up_feeds_subsequent_rules():
    # 999 * 10% = 99.9 -> rounded HALF_UP to 100; then 899 * 10% = 89.9 -> 90
    final, entries = apply_rules(
        999,
        [Rule("percent", Decimal("10"), code="A"), Rule("percent", Decimal("10"), code="B")],
    )
    assert entries == [("A", 100), ("B", 90)]
    assert final == 809


def test_rounding_half_up_fractions():
    # 5 * 10% = 0.5 -> rounds to 1 (half up)
    final, entries = apply_rules(5, [Rule("percent", Decimal("10"), code="A")])
    assert entries == [("A", 1)]
    assert final == 4


# --- US3: rejection ---


def test_negative_amount_rejected():
    with pytest.raises(DiscountError):
        apply_rules(-1, [])


def test_negative_percent_rate_rejected():
    with pytest.raises(DiscountError):
        apply_rules(10000, [Rule("percent", Decimal("-5"), code="A")])


def test_percent_rate_above_100_rejected():
    with pytest.raises(DiscountError):
        apply_rules(10000, [Rule("percent", Decimal("100.01"), code="A")])


def test_non_positive_fixed_rejected():
    with pytest.raises(DiscountError):
        apply_rules(10000, [Rule("fixed", Decimal("0"), code="F")])
    with pytest.raises(DiscountError):
        apply_rules(10000, [Rule("fixed", Decimal("-3"), code="F")])


def test_non_minor_unit_fixed_rejected():
    with pytest.raises(DiscountError):
        apply_rules(10000, [Rule("fixed", Decimal("3.333"), code="F")])


def test_negative_cap_rejected():
    with pytest.raises(DiscountError):
        apply_rules(10000, [Rule("percent", Decimal("10"), cap=-1, code="A")])


def test_unknown_kind_rejected():
    with pytest.raises(DiscountError):
        apply_rules(10000, [Rule("bogus", Decimal("10"), code="X")])


def test_rejection_is_whole_operation_no_partial_application():
    rules = [
        Rule("percent", Decimal("10"), code="OK"),
        Rule("percent", Decimal("200"), code="BAD"),
    ]
    with pytest.raises(DiscountError):
        apply_rules(10000, rules)
    # valid first rule followed by negative cap also fails as a whole
    rules = [
        Rule("percent", Decimal("10"), code="OK"),
        Rule("percent", Decimal("10"), cap=-1, code="BAD"),
    ]
    with pytest.raises(DiscountError):
        apply_rules(10000, rules)
