from datetime import date

import pytest

from pricing.proration import ProrationError, prorate


def test_full_period_returns_the_monthly_amount():
    assert prorate(3100, date(2024, 1, 1), date(2024, 2, 1), date(2024, 1, 1), date(2024, 2, 1)) == 3100


def test_half_of_january():
    assert prorate(3100, date(2024, 1, 1), date(2024, 1, 16), date(2024, 1, 1), date(2024, 2, 1)) == 1500


def test_contained_interval_fraction():
    # US1 scenario 1: 10 of 30 days of 300 -> 100
    assert prorate(300, date(2024, 1, 5), date(2024, 1, 15), date(2024, 1, 1), date(2024, 1, 31)) == 100


def test_month_length_day_counts():
    # Half-open day counting: Jan 1-16 of Jan 1-Feb 1 (31 days) of 3100 -> 1500
    assert prorate(3100, date(2024, 1, 1), date(2024, 1, 16), date(2024, 1, 1), date(2024, 2, 1)) == 1500
    # True calendar lengths for 28-31 day periods: one day of 2800/28 = 100, 2900/29, 3000/30, 3100/31
    assert prorate(2800, date(2024, 2, 1), date(2024, 2, 2), date(2024, 2, 1), date(2024, 2, 29)) == 100
    assert prorate(2900, date(2023, 2, 1), date(2023, 2, 2), date(2023, 2, 1), date(2023, 3, 1)) == 100
    assert prorate(3000, date(2024, 4, 1), date(2024, 4, 2), date(2024, 4, 1), date(2024, 5, 1)) == 100
    assert prorate(3100, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1), date(2024, 2, 1)) == 100


def test_clamp_start_before_period():
    # US2 scenario 1: interval starts before period start, ends inside
    assert prorate(300, date(2023, 12, 20), date(2024, 1, 15), date(2024, 1, 1), date(2024, 1, 31)) == 150


def test_clamp_end_after_period():
    # US2 scenario 2: interval starts inside, ends after period end
    assert prorate(300, date(2024, 1, 16), date(2024, 2, 10), date(2024, 1, 1), date(2024, 1, 31)) == 150


def test_enclosing_interval_full_amount():
    # US2 scenario 3 / FR-004: interval encloses the period -> full monthly amount
    assert prorate(300, date(2023, 12, 20), date(2024, 2, 1), date(2024, 1, 1), date(2024, 1, 31)) == 300


def test_invalid_period_errors():
    # FR-006: reversed period; FR-009: zero-length period
    with pytest.raises(ProrationError):
        prorate(300, date(2024, 1, 5), date(2024, 1, 10), date(2024, 1, 31), date(2024, 1, 1))
    with pytest.raises(ProrationError):
        prorate(300, date(2024, 1, 5), date(2024, 1, 10), date(2024, 1, 1), date(2024, 1, 1))


def test_reversed_interval_error():
    # FR-007: reversed interval raises even though clamping would hide it
    with pytest.raises(ProrationError):
        prorate(300, date(2024, 1, 15), date(2024, 1, 1), date(2024, 1, 1), date(2024, 1, 31))


def test_zero_overlap_returns_zero():
    # FR-008: zero-overlap and boundary-touching intervals return 0, not an error
    assert prorate(300, date(2024, 2, 1), date(2024, 3, 1), date(2024, 1, 1), date(2024, 1, 31)) == 0
    assert prorate(300, date(2023, 12, 1), date(2024, 1, 1), date(2024, 1, 1), date(2024, 1, 31)) == 0
    assert prorate(300, date(2024, 1, 31), date(2024, 2, 5), date(2024, 1, 1), date(2024, 1, 31)) == 0


def test_zero_length_interval_zero_charge():
    # Zero-length interval inside the period returns 0
    assert prorate(300, date(2024, 1, 10), date(2024, 1, 10), date(2024, 1, 1), date(2024, 1, 31)) == 0
