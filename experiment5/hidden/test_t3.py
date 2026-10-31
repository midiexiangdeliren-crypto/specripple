"""Reviewer-held acceptance for T3. Not part of the agent's repository."""

from datetime import date

import pytest

from pricing.proration import ProrationError, prorate


def test_full_leap_february():
    assert prorate(2900, date(2024, 2, 1), date(2024, 3, 1), date(2024, 2, 1), date(2024, 3, 1)) == 2900


def test_half_of_leap_february():
    assert prorate(2900, date(2024, 2, 1), date(2024, 2, 15), date(2024, 2, 1), date(2024, 3, 1)) == 1400


def test_half_of_non_leap_february():
    assert prorate(2800, date(2023, 2, 1), date(2023, 2, 15), date(2023, 2, 1), date(2023, 3, 1)) == 1400


def test_leap_day_itself():
    assert prorate(2900, date(2024, 2, 29), date(2024, 3, 1), date(2024, 2, 1), date(2024, 3, 1)) == 100


def test_clamped_at_the_start():
    assert prorate(3100, date(2023, 12, 15), date(2024, 1, 16), date(2024, 1, 1), date(2024, 2, 1)) == 1500


def test_clamped_at_the_end():
    assert prorate(3100, date(2024, 1, 20), date(2024, 2, 5), date(2024, 1, 1), date(2024, 2, 1)) == 1200


def test_outside_the_period_is_zero():
    assert prorate(3100, date(2023, 12, 1), date(2023, 12, 15), date(2024, 1, 1), date(2024, 2, 1)) == 0
    assert prorate(3100, date(2024, 2, 1), date(2024, 2, 15), date(2024, 1, 1), date(2024, 2, 1)) == 0


def test_empty_or_reversed_request_is_zero():
    assert prorate(3100, date(2024, 1, 5), date(2024, 1, 5), date(2024, 1, 1), date(2024, 2, 1)) == 0
    assert prorate(3100, date(2024, 1, 5), date(2024, 1, 1), date(2024, 1, 1), date(2024, 2, 1)) == 0


def test_rounding_happens_once_half_up():
    assert prorate(31, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1), date(2024, 1, 3)) == 16


def test_cross_year_clamp():
    assert prorate(3100, date(2023, 12, 20), date(2024, 1, 10), date(2023, 12, 1), date(2024, 1, 1)) == 1200


def test_invalid_period_or_amount():
    with pytest.raises(ProrationError):
        prorate(3100, date(2024, 1, 1), date(2024, 1, 2), date(2024, 2, 1), date(2024, 1, 1))
    with pytest.raises(ProrationError):
        prorate(3100, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1), date(2024, 1, 1))
    with pytest.raises(ProrationError):
        prorate(-1, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1), date(2024, 2, 1))
