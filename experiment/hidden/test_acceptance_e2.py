"""Extra hidden acceptance checks for case OF-2 (harder ripple).

The finance export keeps its own copy of the rate table; a change that only
touches the checkout modules leaves the export stale. Behaviour-level only.
"""

import pytest

from app.pricing import discount_rate
from app.reports import rate_snapshot


def test_d1_export_snapshot_uses_new_gold_rate():
    assert rate_snapshot()["rates"]["gold"] == pytest.approx(0.12)


def test_d2_export_snapshot_has_platinum_tier():
    rates = rate_snapshot()["rates"]
    assert "platinum" in rates
    assert rates["platinum"] == pytest.approx(0.20)


def test_d3_export_snapshot_threshold_is_199():
    assert rate_snapshot()["free_shipping_threshold_yuan"] == pytest.approx(199.0)


def test_d4_export_snapshot_matches_checkout_rates():
    rates = rate_snapshot()["rates"]
    assert rates["regular"] == pytest.approx(discount_rate("regular"))
    assert rates["silver"] == pytest.approx(discount_rate("silver"))
    assert rates["gold"] == pytest.approx(discount_rate("gold"))
    assert rates["platinum"] == pytest.approx(discount_rate("platinum"))
