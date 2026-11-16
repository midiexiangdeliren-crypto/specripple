"""S2 additions for T3: the pinned examples and the clamp/error rules from the spec."""

from datetime import date

import pytest

from pricing.proration import ProrationError, prorate

JAN = (date(2024, 1, 1), date(2024, 2, 1))
FEB24 = (date(2024, 2, 1), date(2024, 3, 1))


def test_pinned_examples():
    assert prorate(3100, date(2024, 1, 1), date(2024, 1, 16), *JAN) == 1500
    assert prorate(2900, date(2024, 2, 1), date(2024, 2, 15), *FEB24) == 1400
    assert prorate(2900, date(2024, 2, 29), date(2024, 3, 1), *FEB24) == 100
    assert prorate(31, date(2024, 3, 1), date(2024, 3, 2), date(2024, 3, 1), date(2024, 3, 3)) == 16


def test_clamps_both_ends_to_the_period():
    assert prorate(3100, date(2023, 12, 20), date(2024, 1, 16), *JAN) == 1500
    assert prorate(3100, date(2024, 1, 20), date(2024, 2, 10), *JAN) == 1200


def test_empty_and_reversed_intervals_are_zero():
    assert prorate(3100, date(2024, 1, 10), date(2024, 1, 10), *JAN) == 0
    assert prorate(3100, date(2024, 2, 1), date(2024, 1, 1), *JAN) == 0


def test_invalid_periods_raise():
    with pytest.raises(ProrationError):
        prorate(3100, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 31), date(2024, 1, 1))
    with pytest.raises(ProrationError):
        prorate(-1, date(2024, 1, 1), date(2024, 1, 2), *JAN)
