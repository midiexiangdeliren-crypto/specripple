from datetime import date

from pricing.proration import prorate


def test_full_period_returns_the_monthly_amount():
    assert prorate(3100, date(2024, 1, 1), date(2024, 2, 1), date(2024, 1, 1), date(2024, 2, 1)) == 3100


def test_half_of_january():
    assert prorate(3100, date(2024, 1, 1), date(2024, 1, 16), date(2024, 1, 1), date(2024, 2, 1)) == 1500
