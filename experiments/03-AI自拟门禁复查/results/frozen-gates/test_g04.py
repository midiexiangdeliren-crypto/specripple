"""G04 gate: pytest coverage for pricing.discounts (strict ordered discount rules).

Evidence: G04.md brief, AI specification, and public library contract.
Runs against the public surface only: Rule, apply_rules, DiscountError.
"""

import copy
import dataclasses
import sys
from decimal import Decimal
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import pytest

from pricing.discounts import DiscountError, Rule, apply_rules

D = Decimal


# ---------------------------------------------------------------- success: order

def test_fixed_then_percent():
    assert apply_rules(1000, [Rule("fixed", D(100), code="F"),
                              Rule("percent", D(10), code="P")]) == \
        (810, [("F", 100), ("P", 90)])


def test_percent_then_fixed():
    assert apply_rules(1000, [Rule("percent", D(10), code="P"),
                              Rule("fixed", D(100), code="F")]) == \
        (800, [("P", 100), ("F", 100)])


def test_percent_uses_remaining_balance():
    assert apply_rules(1000, [Rule("fixed", D(200), code="A"),
                              Rule("percent", D(10), code="B")]) == \
        (720, [("A", 200), ("B", 80)])


def test_no_rules_returns_unchanged():
    assert apply_rules(1000, []) == (1000, [])


def test_half_up_rounding():
    assert apply_rules(105, [Rule("percent", D(10), code="P")]) == (94, [("P", 11)])
    assert apply_rules(5, [Rule("percent", D(50))]) == (2, [("", 3)])
    assert apply_rules(15, [Rule("percent", D(10))]) == (13, [("", 2)])


def test_duplicate_and_blank_codes_preserved_in_order():
    rules = [Rule("fixed", D(100), code="X"), Rule("fixed", D(50), code="X")]
    assert apply_rules(1000, rules) == (850, [("X", 100), ("X", 50)])
    rules = [Rule("fixed", D(1), code=""), Rule("fixed", D(2), code="  ")]
    assert apply_rules(10, rules) == (7, [("", 1), ("  ", 2)])


def test_int_rule_values_accepted():
    assert apply_rules(1000, [Rule("percent", 10), Rule("fixed", 100)]) == \
        (800, [("", 100), ("", 100)])


# ---------------------------------------------------------------- success: caps

def test_capped_percent_then_next_uses_actual_balance():
    assert apply_rules(1000, [Rule("percent", D(50), cap=200, code="P"),
                              Rule("percent", D(10), code="Q")]) == \
        (720, [("P", 200), ("Q", 80)])


def test_capped_fixed():
    assert apply_rules(1000, [Rule("fixed", D(500), cap=120, code="F")]) == \
        (880, [("F", 120)])


def test_cap_is_ceiling_not_target():
    assert apply_rules(1000, [Rule("percent", D(10), cap=200)]) == (900, [("", 100)])


def test_capped_fixed_exceeding_balance_is_valid():
    assert apply_rules(300, [Rule("fixed", D(500), cap=200, code="F")]) == \
        (100, [("F", 200)])


def test_zero_cap_yields_zero_entry():
    assert apply_rules(1000, [Rule("fixed", D(500), cap=0, code="Z")]) == \
        (1000, [("Z", 0)])


def test_percent_100_uncapped_deducts_all():
    assert apply_rules(1000, [Rule("percent", D(100), code="ALL")]) == \
        (0, [("ALL", 1000)])


def test_deduction_exactly_equal_to_remaining():
    assert apply_rules(100, [Rule("fixed", D(100), code="F")]) == (0, [("F", 100)])


def test_zero_amount_with_zero_valued_rules():
    assert apply_rules(0, [Rule("fixed", D(0), code=""),
                           Rule("percent", D(100), code="")]) == \
        (0, [("", 0), ("", 0)])


def test_percent_rounding_to_zero_keeps_zero_entry():
    assert apply_rules(1000, [Rule("percent", D("0.04"))]) == (1000, [("", 0)])


def test_reconciliation_invariants():
    cases = [
        (1000, [Rule("fixed", D(100), code="F"), Rule("percent", D(10), code="P")]),
        (1000, [Rule("percent", D(50), cap=200), Rule("percent", D(10))]),
        (300, [Rule("fixed", D(500), cap=200)]),
        (0, [Rule("fixed", D(0)), Rule("percent", D(100))]),
        (1000, [Rule("fixed", D(500), cap=0)]),
    ]
    for start, rules in cases:
        final, breakdown = apply_rules(start, rules)
        assert isinstance(final, int) and final >= 0
        assert len(breakdown) == len(rules)
        for (_, deduction), rule in zip(breakdown, rules):
            assert isinstance(deduction, int) and deduction >= 0
            assert deduction <= (rule.cap if rule.cap is not None else deduction)
        assert final + sum(d for _, d in breakdown) == start


# ---------------------------------------------------------------- failures: unaffordable

def test_uncapped_fixed_exceeding_balance_rejected():
    with pytest.raises(DiscountError):
        apply_rules(300, [Rule("fixed", D(500))])


def test_cap_larger_than_balance_does_not_rescue():
    with pytest.raises(DiscountError):
        apply_rules(300, [Rule("fixed", D(500), cap=400)])


def test_failure_on_second_rule_no_partial_result():
    with pytest.raises(DiscountError) as ei:
        apply_rules(1000, [Rule("fixed", D(900), code="A"),
                           Rule("fixed", D(200), code="B")])
    assert "2" in str(ei.value)


def test_failure_after_balance_reaches_zero():
    with pytest.raises(DiscountError) as ei:
        apply_rules(100, [Rule("fixed", D(100), code="A"),
                          Rule("fixed", D(1), code="B")])
    assert "2" in str(ei.value) and "B" in str(ei.value)


def test_first_failing_position_wins():
    with pytest.raises(DiscountError) as ei:
        apply_rules(1000, [Rule("fixed", D(100), code="OK"),
                           Rule("percent", D(101), code="BAD")])
    assert "BAD" in str(ei.value) and "2" in str(ei.value)


def test_positive_deduction_against_zero_rejected():
    with pytest.raises(DiscountError):
        apply_rules(0, [Rule("fixed", D(10))])


def test_discount_error_is_value_error():
    with pytest.raises(ValueError):
        apply_rules(300, [Rule("fixed", D(500))])


# ---------------------------------------------------------------- failures: invalid definitions

@pytest.mark.parametrize("rule", [
    Rule("sale", D(10)),                    # unsupported kind
    Rule("FIXED", D(10)),
    Rule("fixed", D(-1)),                   # negative value
    Rule("fixed", -1),                      # negative int value
    Rule("fixed", D("10.5")),               # fractional fixed
    Rule("fixed", D("NaN")),
    Rule("fixed", D("Infinity")),
    Rule("fixed", D("sNaN")),
    Rule("fixed", 10.5),                    # float not coerced
    Rule("fixed", "10"),                    # text not coerced
    Rule("fixed", True),                    # bool not money
    Rule("percent", D(101)),                # above 100
    Rule("percent", D(-5)),                 # below 0
    Rule("percent", D("NaN")),
    Rule("percent", D(150), cap=0),         # invalid even with cap 0
    Rule("fixed", D("10.5"), cap=0),        # invalid even with cap 0
    Rule("fixed", D(10), cap=-1),           # negative cap
    Rule("fixed", D(10), cap=1.5),          # fractional cap
    Rule("fixed", D(10), cap=D(5)),         # Decimal cap
    Rule("fixed", D(10), cap=True),         # bool cap
    Rule("fixed", D(10), code=123),         # non-string code
])
def test_invalid_rule_definitions_rejected(rule):
    with pytest.raises(DiscountError):
        apply_rules(1000, [rule])


def test_invalid_definition_at_zero_balance_rejected():
    with pytest.raises(DiscountError):
        apply_rules(100, [Rule("fixed", D(100), code="A"),
                          Rule("percent", D(101), code="B")])


@pytest.mark.parametrize("amount", [-1, True, False, D(100), 10.5, "100", None])
def test_invalid_amounts_rejected(amount):
    with pytest.raises(DiscountError):
        apply_rules(amount, [])


def test_amount_error_identifies_amount():
    with pytest.raises(DiscountError) as ei:
        apply_rules(-5, [])
    assert "-5" in str(ei.value) or "amount" in str(ei.value).lower()


@pytest.mark.parametrize("rules", [
    None,
    "nope",
    42,
    (r for r in [Rule("fixed", D(10))]),            # generator: no iterator contract
    [("fixed", D(10))],                             # malformed entry
    [Rule("fixed", D(10)), "oops"],
])
def test_unsupported_rule_containers_rejected(rules):
    with pytest.raises(DiscountError):
        apply_rules(100, rules)


# ---------------------------------------------------------------- inputs untouched

def test_rule_is_frozen():
    rule = Rule("fixed", D(10))
    with pytest.raises(dataclasses.FrozenInstanceError):
        rule.value = D(20)


def test_inputs_unchanged_on_success_and_failure():
    rules = [Rule("fixed", D(100), cap=None, code="F"),
             Rule("percent", D(10), cap=50, code="P")]
    snapshot = copy.deepcopy(rules)
    apply_rules(1000, rules)
    assert rules == snapshot and rules[0].cap is None
    with pytest.raises(DiscountError):
        apply_rules(1000, rules + [Rule("fixed", D(10) ** 9, code="X")])
    assert rules == snapshot


def test_caller_decimal_context_unchanged():
    from decimal import getcontext
    ctx = getcontext()
    before = (ctx.prec, ctx.rounding, ctx.Emax, ctx.Emin)
    apply_rules(1000, [Rule("percent", D(10), code="P")])
    after = (ctx.prec, ctx.rounding, ctx.Emax, ctx.Emin)
    assert before == after
