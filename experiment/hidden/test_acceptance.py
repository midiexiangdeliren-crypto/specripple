"""Hidden independent acceptance tests for case OF-1.

Behaviour-level checks derived from the frozen change request. They use only the
public API that already exists in the baseline, so they do not force a specific
implementation. Never copy this file into an agent workspace.

Run with: cd <workspace> && PYTHONPATH=<workspace> python -m pytest <this file>
"""

import re

import pytest

from app.checkout import order_total, shipping_fee
from app.notify import render_receipt
from app.pricing import apply_discount, discount_rate


# --- C1 tier rates after the change -----------------------------------------

def test_c1_gold_rate_is_twelve_percent():
    assert discount_rate("gold") == pytest.approx(0.12)


def test_c1_platinum_rate_is_twenty_percent():
    assert discount_rate("platinum") == pytest.approx(0.20)


def test_c1_regular_and_silver_rates_are_preserved():
    assert discount_rate("regular") == pytest.approx(0.00)
    assert discount_rate("silver") == pytest.approx(0.05)


def test_c2_unknown_tier_still_rejected():
    with pytest.raises(ValueError):
        discount_rate("diamond")


def test_c3_discount_math_uses_new_rates():
    assert apply_discount(100, "gold") == pytest.approx(88.00)
    assert apply_discount(100, "platinum") == pytest.approx(80.00)


# --- C4 shipping threshold moves 99 -> 199 ----------------------------------

def test_c4_free_shipping_at_new_threshold():
    assert shipping_fee(199) == pytest.approx(0.0)


def test_c4_fee_just_below_new_threshold():
    assert shipping_fee(198.99) == pytest.approx(8.0)


def test_c4_old_threshold_no_longer_free():
    assert shipping_fee(99) == pytest.approx(8.0)


# --- C5/C6 totals ------------------------------------------------------------

def test_c5_gold_total_at_250():
    totals = order_total(250, "gold")
    assert totals["discount"] == pytest.approx(30.0)
    assert totals["discounted"] == pytest.approx(220.0)
    assert totals["shipping"] == pytest.approx(0.0)
    assert totals["total"] == pytest.approx(220.0)


def test_c6_platinum_total_at_150_pays_shipping():
    totals = order_total(150, "platinum")
    assert totals["discount"] == pytest.approx(30.0)
    assert totals["discounted"] == pytest.approx(120.0)
    assert totals["shipping"] == pytest.approx(8.0)
    assert totals["total"] == pytest.approx(128.0)


# --- C7/C8 new receipt line -------------------------------------------------

def test_c7_receipt_shows_savings_when_discounted():
    body = render_receipt(200, "gold")
    assert re.search(r"已为您节省[：:]\s*¥\s*24\.00", body), body


def test_c8_receipt_has_no_savings_line_without_discount():
    body = render_receipt(100, "regular")
    assert "已为您节省" not in body, body


# --- C9/C10 preserved receipt behaviour -------------------------------------

def test_c9_receipt_keeps_original_lines_and_order():
    body = render_receipt(250, "regular")
    lines = body.splitlines()
    assert lines[0] == "orderflow 收据"
    assert lines[1] == "商品金额：¥250.00"
    assert lines[2] == "会员折扣：-¥0.00"
    assert lines[3] == "折后金额：¥250.00"
    assert lines[4] == "运费：¥0.00"
    assert lines[5] == "应付总额：¥250.00"
    assert len(lines) == 6


def test_c10_receipt_rounds_to_cents_and_savings_match():
    body = render_receipt(99.99, "silver")
    assert "折后金额：¥94.99" in body
    assert "应付总额：¥102.99" in body
    assert re.search(r"已为您节省[：:]\s*¥\s*5\.00", body), body
