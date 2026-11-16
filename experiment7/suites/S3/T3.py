from datetime import date

import pytest

from pricing.proration import ProrationError, prorate


# spec: "Both intervals are half-open: the start day is included, the end day is not."
def test_half_open_interval_excludes_end_day():
    assert prorate(
        3100,
        date(2024, 1, 1),
        date(2024, 1, 16),
        date(2024, 1, 1),
        date(2024, 2, 1),
    ) == 1500


# spec: "The requested interval is clamped to the billing period before counting days."
def test_interval_is_clamped_at_period_start():
    assert prorate(
        3100,
        date(2023, 12, 25),
        date(2024, 1, 11),
        date(2024, 1, 1),
        date(2024, 2, 1),
    ) == 1000


# spec: "The requested interval is clamped to the billing period before counting days."
def test_interval_is_clamped_at_period_end():
    assert prorate(
        3100,
        date(2024, 1, 22),
        date(2024, 2, 10),
        date(2024, 1, 1),
        date(2024, 2, 1),
    ) == 1000


# spec: "The requested interval is clamped to the billing period before counting days."
def test_interval_covering_period_is_clamped_to_entire_period():
    assert prorate(
        3100,
        date(2023, 12, 1),
        date(2024, 3, 1),
        date(2024, 1, 1),
        date(2024, 2, 1),
    ) == 3100


# spec: "If the clamped interval is empty or reversed (`start >= end`), the result is 0."
def test_interval_after_period_is_empty_after_clamping():
    assert prorate(
        3100,
        date(2024, 2, 1),
        date(2024, 2, 10),
        date(2024, 1, 1),
        date(2024, 2, 1),
    ) == 0


# spec: "If the clamped interval is empty or reversed (`start >= end`), the result is 0."
def test_interval_before_period_is_empty_after_clamping():
    assert prorate(
        3100,
        date(2023, 12, 1),
        date(2023, 12, 10),
        date(2024, 1, 1),
        date(2024, 2, 1),
    ) == 0


# spec: "If the clamped interval is empty or reversed (`start >= end`), the result is 0."
def test_equal_requested_boundaries_return_zero():
    assert prorate(
        3100,
        date(2024, 1, 15),
        date(2024, 1, 15),
        date(2024, 1, 1),
        date(2024, 2, 1),
    ) == 0


# spec: "If the clamped interval is empty or reversed (`start >= end`), the result is 0."
def test_reversed_requested_boundaries_return_zero():
    assert prorate(
        3100,
        date(2024, 1, 20),
        date(2024, 1, 10),
        date(2024, 1, 1),
        date(2024, 2, 1),
    ) == 0


# spec: "period_start < period_end is required; otherwise ProrationError."
def test_equal_period_boundaries_raise_proration_error():
    with pytest.raises(ProrationError):
        prorate(
            3100,
            date(2024, 1, 1),
            date(2024, 1, 2),
            date(2024, 1, 1),
            date(2024, 1, 1),
        )


# spec: "period_start < period_end is required; otherwise ProrationError."
def test_reversed_period_boundaries_raise_proration_error():
    with pytest.raises(ProrationError):
        prorate(
            3100,
            date(2024, 1, 1),
            date(2024, 1, 2),
            date(2024, 1, 2),
            date(2024, 1, 1),
        )


# spec: "monthly < 0 raises ProrationError."
def test_negative_monthly_raises_proration_error():
    with pytest.raises(ProrationError):
        prorate(
            -1,
            date(2024, 1, 1),
            date(2024, 1, 2),
            date(2024, 1, 1),
            date(2024, 2, 1),
        )


# spec: "Days are calendar days in UTC. The library only receives naive `date` objects; do not introduce timezones."
def test_calendar_days_are_counted_across_month_boundary():
    assert prorate(
        1000,
        date(2024, 1, 31),
        date(2024, 2, 2),
        date(2024, 1, 31),
        date(2024, 2, 3),
    ) == 667


# spec: "Leap years follow the calendar: February 2024 has 29 days."
def test_february_2024_has_29_calendar_days():
    assert prorate(
        2900,
        date(2024, 2, 1),
        date(2024, 2, 15),
        date(2024, 2, 1),
        date(2024, 3, 1),
    ) == 1400


# spec: "Leap years follow the calendar: February 2023 has 28 days."
def test_february_2023_has_28_calendar_days():
    assert prorate(
        2800,
        date(2023, 2, 28),
        date(2023, 3, 1),
        date(2023, 2, 1),
        date(2023, 3, 1),
    ) == 100


# spec: "`monthly=2900`, February 2024, `[Feb 29, Mar 1)` → 100."
def test_leap_day_proration_example():
    assert prorate(
        2900,
        date(2024, 2, 29),
        date(2024, 3, 1),
        date(2024, 2, 1),
        date(2024, 3, 1),
    ) == 100


# spec: "The result is `round_half_up(monthly * covered_days / total_days)`, computed with exact decimal arithmetic and rounded once, at the end."
def test_rounding_occurs_once_at_the_end():
    assert prorate(
        100,
        date(2024, 1, 1),
        date(2024, 1, 3),
        date(2024, 1, 1),
        date(2024, 1, 4),
    ) == 67


# spec: "`monthly=31`, a two-day period, `[day 1, day 2)` → 16 (15.5 rounds half-up)."
def test_half_up_rounding_example():
    assert prorate(
        31,
        date(2024, 1, 1),
        date(2024, 1, 2),
        date(2024, 1, 1),
        date(2024, 1, 3),
    ) == 16
