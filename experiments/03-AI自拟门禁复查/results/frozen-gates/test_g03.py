"""G03 gate: ordered discount rules with per-rule caps in pricing.discounts.

Evidence: G03.md (spec FR-001..FR-011, acceptance scenarios, edge cases) and
the public Python contract for pricing.discounts. Validation happens in
apply_rules; Rule construction is permissive.
"""
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
for _cand in (
    _HERE / "src",
    _HERE,
    _HERE.parent / "src",
    _HERE.parent,
    _HERE.parent.parent / "src",
):
    if _cand.is_dir() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

from pricing.discounts import DiscountError, Rule, apply_rules  # noqa: E402

D = Decimal


# ---------------------------------------------------------------- US1: order + caps
def test_capped_percent_then_fixed():
    rules = [Rule("percent", D(20), cap=150, code="P"), Rule("fixed", 100, code="F")]
    assert apply_rules(1000, rules) == (750, [("P", 150), ("F", 100)])


def test_same_rules_reversed_preserve_breakdown_order():
    rules = [Rule("fixed", 100, code="F"), Rule("percent", D(20), cap=150, code="P")]
    assert apply_rules(1000, rules) == (750, [("F", 100), ("P", 150)])


def test_uncapped_order_sensitive_totals():
    fwd = [Rule("percent", D(20), code="P"), Rule("fixed", 100, code="F")]
    rev = [Rule("fixed", 100, code="F"), Rule("percent", D(20), code="P")]
    assert apply_rules(1000, fwd) == (700, [("P", 200), ("F", 100)])
    assert apply_rules(1000, rev) == (720, [("F", 100), ("P", 180)])


def test_fixed_cap_limits_discount():
    assert apply_rules(1000, [Rule("fixed", 400, cap=120, code="F")]) == (880, [("F", 120)])


def test_cap_above_discount_is_not_binding():
    assert apply_rules(1000, [Rule("percent", D(20), cap=500, code="P")]) == (800, [("P", 200)])


# ---------------------------------------------------------------- US2: rejection
def test_oversized_fixed_discount_rejected_not_clipped():
    with pytest.raises(DiscountError) as ei:
        apply_rules(300, [Rule("fixed", 500)])
    assert "1" in str(ei.value)  # one-based position identified


def test_explicit_cap_makes_oversized_rule_fulfillable():
    assert apply_rules(300, [Rule("fixed", 500, cap=200)]) == (100, [("", 200)])


def test_second_rule_unaffordable_rejected_not_clipped_or_skipped():
    with pytest.raises(DiscountError) as ei:
        apply_rules(300, [Rule("fixed", 200), Rule("fixed", 150)])
    assert "2" in str(ei.value)


def test_unaffordable_first_rule_beats_invalid_second_rule():
    with pytest.raises(DiscountError) as ei:
        apply_rules(300, [Rule("fixed", 500), Rule("percent", D(101))])
    assert "1" in str(ei.value)


def test_amount_validated_before_rules():
    with pytest.raises(DiscountError):
        apply_rules(-1, [Rule("percent", D(101))])


@pytest.mark.parametrize(
    "rule",
    [
        Rule("percent", D(101)),
        Rule("percent", D("100.01")),
        Rule("percent", D(-1)),
        Rule("percent", float("nan")),
        Rule("percent", float("inf")),
        Rule("percent", "20"),
        Rule("percent", True),
        Rule("Percent", D(10)),  # no case normalization
        Rule("bogus", D(10)),  # unknown kind, no aliases
        Rule("fixed", D("1.5")),  # fractional fixed rejected, not rounded
        Rule("fixed", 1.5),
        Rule("fixed", -5),
        Rule("fixed", float("nan")),
        Rule("fixed", float("inf")),
        Rule("fixed", True),  # bool is not a number here
        Rule("fixed", "100"),  # strings rejected
        Rule("fixed", Fraction(1, 2)),
        Rule("fixed", D(10), cap=-1),
        Rule("fixed", D(10), cap=D("1.5")),  # fractional cap rejected
        Rule("fixed", D(10), cap=1.5),
        Rule("fixed", D(10), cap=True),  # bool cap rejected
        Rule("percent", D(10), cap=float("inf")),
    ],
)
def test_invalid_rules_rejected(rule):
    with pytest.raises(DiscountError):
        apply_rules(1000, [rule])


def test_invalid_terms_stay_invalid_when_capped_or_balance_is_zero():
    with pytest.raises(DiscountError):
        apply_rules(0, [Rule("percent", D(101), cap=0)])
    with pytest.raises(DiscountError):
        apply_rules(1000, [Rule("percent", D(150), cap=10)])  # cap can't fix out-of-range %


@pytest.mark.parametrize(
    "amount",
    [-1, D("-0.5"), D("100.5"), 100.5, True, False, float("nan"), float("inf"), "100", None],
)
def test_invalid_starting_amount_rejected_even_with_no_rules(amount):
    with pytest.raises(DiscountError):
        apply_rules(amount, [])


def test_malformed_entries_rejected_positionally():
    with pytest.raises(DiscountError):
        apply_rules(100, [42])
    with pytest.raises(DiscountError):
        apply_rules(100, [None])


# ---------------------------------------------------------------- US3: rounding + breakdown
def test_half_up_rounding():
    assert apply_rules(105, [Rule("percent", D(10), code="HALF")]) == (94, [("HALF", 11)])


def test_rounding_applied_before_cap():
    assert apply_rules(105, [Rule("percent", D(10), cap=10, code="HALF")]) == (95, [("HALF", 10)])


def test_repeated_blank_codes_and_zero_entries_preserved():
    rules = [
        Rule("percent", D(0), code="X"),
        Rule("fixed", 0, code=""),
        Rule("fixed", 5, cap=0, code="X"),
    ]
    assert apply_rules(100, rules) == (100, [("X", 0), ("", 0), ("X", 0)])


def test_no_rules_returns_normalized_amount_and_empty_breakdown():
    assert apply_rules(1000, []) == (1000, [])
    assert apply_rules(D("1000.0"), []) == (1000, [])


def test_zero_starting_amount_valid():
    assert apply_rules(0, [Rule("percent", D(100)), Rule("fixed", 5, cap=0)]) == (
        0,
        [("", 0), ("", 0)],
    )
    with pytest.raises(DiscountError):
        apply_rules(0, [Rule("fixed", 5)])  # positive fixed without zero cap


def test_balance_exhaustion_does_not_bypass_later_rules():
    with pytest.raises(DiscountError):
        apply_rules(100, [Rule("percent", D(100)), Rule("fixed", 150)])
    assert apply_rules(100, [Rule("percent", D(100)), Rule("fixed", 150, cap=0)]) == (
        0,
        [("", 100), ("", 0)],
    )


def test_percent_boundaries_inclusive():
    assert apply_rules(1000, [Rule("percent", D(0), code="Z")]) == (1000, [("Z", 0)])
    assert apply_rules(1000, [Rule("percent", D(100), code="ALL")]) == (0, [("ALL", 1000)])


def test_fractional_percent_and_integral_normalization():
    assert apply_rules(1000, [Rule("percent", D("12.5"))]) == (875, [("", 125)])
    assert apply_rules(1000, [Rule("percent", 12.5)]) == (875, [("", 125)])
    assert apply_rules(1000, [Rule("fixed", D("100.0"))]) == (900, [("", 100)])
    assert apply_rules(1000, [Rule("fixed", 100.0)]) == (900, [("", 100)])
    assert apply_rules(1000, [Rule("fixed", 400, cap=120.0, code="F")]) == (880, [("F", 120)])


def test_tuple_rules_follow_rule_semantics():
    assert apply_rules(1000, [("fixed", 400, 120, "F")]) == (880, [("F", 120)])


def test_error_is_value_error():
    assert issubclass(DiscountError, ValueError)


# ---------------------------------------------------------------- reconciliation + immutability
def test_breakdown_reconciles_to_starting_amount():
    final, entries = apply_rules(
        1234,
        [Rule("percent", D("12.5"), cap=100, code="A"), Rule("fixed", 200, code="B")],
    )
    assert [c for c, _ in entries] == ["A", "B"]
    assert final >= 0 and all(d >= 0 for _, d in entries)
    assert final + sum(d for _, d in entries) == 1234


def test_inputs_not_mutated_on_success_or_failure():
    rules = [Rule("fixed", 100, cap=50, code="A"), Rule("percent", D(20), code="B")]
    snapshot = [(r.kind, r.value, r.cap, r.code) for r in rules]
    apply_rules(1000, rules)
    assert [(r.kind, r.value, r.cap, r.code) for r in rules] == snapshot
    with pytest.raises(DiscountError):
        apply_rules(10, rules)  # second rule unaffordable
    assert [(r.kind, r.value, r.cap, r.code) for r in rules] == snapshot
