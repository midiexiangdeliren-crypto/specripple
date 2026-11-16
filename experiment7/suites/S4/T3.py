from datetime import date

import pytest

from pricing.proration import ProrationError, prorate


# spec: R1
def test_full_requested_interval_returns_monthly_amount():
    assert prorate(3100, date(2024, 1, 1), date(2024, 2, 1), date(2024, 1, 1), date(2024, 2, 1)) == 3100


# spec: R1
def test_start_day_is_included():
    assert prorate(300, date(2024, 1, 10), date(2024, 1, 11), date(2024, 1, 10), date(2024, 1, 20)) == 30


# spec: R1
def test_end_day_is_excluded():
    assert prorate(300, date(2024, 1, 10), date(2024, 1, 12), date(2024, 1, 10), date(2024, 1, 20)) == 60


# spec: R1
def test_interval_is_clamped_at_period_start():
    assert prorate(3100, date(2023, 12, 20), date(2024, 1, 16), date(2024, 1, 1), date(2024, 2, 1)) == 1500


# spec: R1
def test_interval_is_clamped_at_period_end():
    assert prorate(3100, date(2024, 1, 16), date(2024, 2, 20), date(2024, 1, 1), date(2024, 2, 1)) == 1600


# spec: R1
def test_interval_can_extend_beyond_both_period_boundaries():
    assert prorate(3100, date(2023, 12, 1), date(2024, 3, 1), date(2024, 1, 1), date(2024, 2, 1)) == 3100


# spec: R1
def test_requested_interval_ending_at_period_start_is_empty():
    assert prorate(3100, date(2023, 12, 1), date(2024, 1, 1), date(2024, 1, 1), date(2024, 2, 1)) == 0


# spec: R1
def test_requested_interval_starting_at_period_end_is_empty():
    assert prorate(3100, date(2024, 2, 1), date(2024, 3, 1), date(2024, 1, 1), date(2024, 2, 1)) == 0


# spec: R1
def test_reversed_requested_interval_is_empty():
    assert prorate(3100, date(2024, 1, 20), date(2024, 1, 10), date(2024, 1, 1), date(2024, 2, 1)) == 0


# spec: R1
def test_zero_length_requested_interval_is_empty():
    day = date(2024, 1, 10)
    assert prorate(3100, day, day, date(2024, 1, 1), date(2024, 2, 1)) == 0


# spec: R1
def test_equal_period_boundaries_raise():
    day = date(2024, 1, 1)
    with pytest.raises(ProrationError):
        prorate(100, day, date(2024, 1, 2), day, day)


# spec: R1
def test_reversed_period_boundaries_raise():
    with pytest.raises(ProrationError):
        prorate(100, date(2024, 1, 1), date(2024, 1, 2), date(2024, 2, 1), date(2024, 1, 1))


# spec: R1
def test_negative_monthly_amount_raises():
    with pytest.raises(ProrationError):
        prorate(-1, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1), date(2024, 2, 1))


# spec: R2
def test_zero_monthly_amount_stays_zero():
    assert prorate(0, date(2024, 1, 1), date(2024, 1, 20), date(2024, 1, 1), date(2024, 2, 1)) == 0


# spec: R2
def test_leap_february_counts_29_calendar_days():
    assert prorate(2900, date(2024, 2, 1), date(2024, 3, 1), date(2024, 2, 1), date(2024, 3, 1)) == 2900


# spec: R2
def test_non_leap_february_counts_28_calendar_days():
    assert prorate(2800, date(2023, 2, 1), date(2023, 3, 1), date(2023, 2, 1), date(2023, 3, 1)) == 2800


# spec: R2
def test_fractional_result_rounds_down_below_half():
    assert prorate(1, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1), date(2024, 1, 4)) == 0


# spec: R2
def test_fractional_result_rounds_half_up():
    assert prorate(31, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1), date(2024, 1, 3)) == 16


# spec: R2
def test_rounding_is_applied_once_after_fractional_day_count():
    assert prorate(100, date(2024, 1, 1), date(2024, 1, 3), date(2024, 1, 1), date(2024, 1, 4)) == 67


# spec: R3
def test_january_example_pins_rounding():
    assert prorate(3100, date(2024, 1, 1), date(2024, 1, 16), date(2024, 1, 1), date(2024, 2, 1)) == 1500


# spec: R3
def test_leap_february_example_pins_rounding():
    assert prorate(2900, date(2024, 2, 1), date(2024, 2, 15), date(2024, 2, 1), date(2024, 3, 1)) == 1400


# spec: R3
def test_leap_day_example_pins_rounding():
    assert prorate(2900, date(2024, 2, 29), date(2024, 3, 1), date(2024, 2, 1), date(2024, 3, 1)) == 100
