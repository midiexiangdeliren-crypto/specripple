"""G05 gate: partial-period proration via pricing.proration (spec + API contract evidence)."""

from datetime import date

import pytest

from pricing.proration import ProrationError, prorate

# Reference period [2024-01-01, 2024-02-01), 31 days, amount 3100 unless noted.
P_START = date(2024, 1, 1)
P_END = date(2024, 2, 1)


def test_full_period_returns_exact_amount():
    assert prorate(3100, P_START, P_END, P_START, P_END) == 3100


@pytest.mark.parametrize(
    "monthly,period_start,period_end,start,end,expected",
    [
        # 31-day month: 15/31 of 3100.
        (3100, date(2024, 1, 1), date(2024, 2, 1), date(2024, 1, 1), date(2024, 1, 16), 1500),
        # Leap February (29 days): 15/29 of 2900.
        (2900, date(2024, 2, 1), date(2024, 3, 1), date(2024, 2, 15), date(2024, 3, 1), 1500),
        # Non-leap February (28 days): 14/28 of 2800.
        (2800, date(2023, 2, 1), date(2023, 3, 1), date(2023, 2, 15), date(2023, 3, 1), 1400),
        # 30-day month: 15/30 of 3000.
        (3000, date(2024, 4, 1), date(2024, 5, 1), date(2024, 4, 16), date(2024, 5, 1), 1500),
        # Year boundary: 1/2 of 200.
        (200, date(2023, 12, 31), date(2024, 1, 2), date(2024, 1, 1), date(2024, 1, 2), 100),
        # Multi-month period, actual 60-day count: 29/60 of 6000.
        (6000, date(2024, 1, 1), date(2024, 3, 1), date(2024, 2, 1), date(2024, 3, 1), 2900),
    ],
)
def test_calendar_day_fractions(monthly, period_start, period_end, start, end, expected):
    assert prorate(monthly, start, end, period_start, period_end) == expected


def test_full_period_exactness_over_month_lengths():
    for monthly, ps, pe in [
        (3100, date(2024, 1, 1), date(2024, 2, 1)),
        (2900, date(2024, 2, 1), date(2024, 3, 1)),
        (2800, date(2023, 2, 1), date(2023, 3, 1)),
        (3000, date(2024, 4, 1), date(2024, 5, 1)),
        (6000, date(2024, 1, 1), date(2024, 3, 1)),
    ]:
        assert prorate(monthly, ps, pe, ps, pe) == monthly


@pytest.mark.parametrize(
    "start,end,expected",
    [
        # Clamping: overlaps kept, outside days discarded.
        (date(2023, 12, 20), date(2024, 1, 16), 1500),
        (date(2024, 1, 16), date(2024, 2, 15), 1600),
        (date(2023, 12, 20), date(2024, 2, 15), 3100),  # covers whole period
        # Non-overlap and touching boundaries (end-exclusive).
        (date(2023, 12, 20), date(2024, 1, 1), 0),
        (date(2024, 2, 1), date(2024, 2, 15), 0),
    ],
)
def test_clamping_and_touching_boundaries(start, end, expected):
    assert prorate(3100, start, end, P_START, P_END) == expected


@pytest.mark.parametrize(
    "start,end",
    [
        (date(2024, 1, 10), date(2024, 1, 10)),   # empty, inside
        (date(2023, 12, 5), date(2023, 12, 5)),   # empty, outside
    ],
)
def test_empty_request_returns_zero(start, end):
    assert prorate(3100, start, end, P_START, P_END) == 0


@pytest.mark.parametrize(
    "monthly,start,end,expected",
    [
        (0, date(2024, 1, 5), date(2024, 1, 20), 0),   # zero amount
        (1, date(2024, 1, 1), date(2024, 1, 2), 1),    # exact half rounds away from zero
        (-1, date(2024, 1, 1), date(2024, 1, 2), -1),  # negative half away from zero
    ],
)
def test_rounding_and_signed_amounts(monthly, start, end, expected):
    assert prorate(monthly, start, end, date(2024, 1, 1), date(2024, 1, 3)) == expected


def test_charge_within_full_amount_and_independent_of_extension():
    charge = prorate(3100, date(2024, 1, 5), date(2024, 1, 20), P_START, P_END)
    assert 0 <= charge <= 3100
    assert prorate(3100, date(2023, 12, 1), date(2024, 1, 20), P_START, P_END) == charge


@pytest.mark.parametrize(
    "period_start,period_end,start,end",
    [
        # Zero-length or reversed period, even with empty/no-overlap request.
        (P_START, P_START, date(2024, 1, 5), date(2024, 1, 10)),
        (date(2024, 2, 1), P_START, date(2024, 1, 5), date(2024, 1, 10)),
        (P_START, P_START, P_START, P_START),
        (date(2024, 2, 1), P_START, date(2023, 12, 1), date(2023, 12, 5)),
    ],
)
def test_invalid_period_raises(period_start, period_end, start, end):
    with pytest.raises(ProrationError):
        prorate(3100, start, end, period_start, period_end)


@pytest.mark.parametrize(
    "start,end",
    [
        (date(2024, 1, 20), date(2024, 1, 5)),    # reversed, inside period
        (date(2024, 3, 10), date(2024, 3, 5)),    # reversed, entirely outside
    ],
)
def test_reversed_request_raises(start, end):
    with pytest.raises(ProrationError):
        prorate(3100, start, end, P_START, P_END)


def test_period_validation_takes_precedence():
    # Both intervals invalid: billing-period error wins.
    with pytest.raises(ProrationError):
        prorate(3100, date(2024, 1, 20), date(2024, 1, 5), date(2024, 2, 1), P_START)


def test_error_is_value_error():
    assert issubclass(ProrationError, ValueError)
    with pytest.raises(ValueError):
        prorate(3100, date(2024, 1, 20), date(2024, 1, 5), P_START, P_END)


def test_keyword_call_supported():
    assert (
        prorate(monthly=3100, start=date(2024, 1, 1), end=date(2024, 1, 16),
                period_start=P_START, period_end=P_END)
        == 1500
    )


def test_result_is_int():
    result = prorate(3100, date(2024, 1, 1), date(2024, 1, 16), P_START, P_END)
    assert isinstance(result, int)
