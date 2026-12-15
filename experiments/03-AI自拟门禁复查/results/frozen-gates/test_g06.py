"""G06 gate: calendar-day proration in pricing.proration (public contract)."""
import sys
from datetime import date
from pathlib import Path

import pytest

# Allow import when the package lives under ./src (contract module: pricing.proration)
_SRC = Path(__file__).resolve().parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from pricing.proration import ProrationError, prorate  # noqa: E402

JAN_P = (date(2024, 1, 1), date(2024, 2, 1))  # 31-day billing period


def p(*, amount, start, end, period=None):
    ps, pe = period or JAN_P
    return prorate(amount, start, end, ps, pe)


# --- US1: pay only for covered calendar days --------------------------------

@pytest.mark.parametrize("period,amount,start,end,expected", [
    (JAN_P, 3100, date(2024, 1, 1), date(2024, 1, 16), 1500),          # 15/31
    ((date(2024, 2, 1), date(2024, 3, 1)), 2900,
     date(2024, 2, 15), date(2024, 3, 1), 1500),                        # 15/29 leap
    ((date(2023, 2, 1), date(2023, 3, 1)), 2800,
     date(2023, 2, 15), date(2023, 3, 1), 1400),                        # 14/28
    ((date(2024, 4, 1), date(2024, 5, 1)), 3000,
     date(2024, 4, 16), date(2024, 5, 1), 1500),                        # 15/30
])
def test_partial_period_acceptance(period, amount, start, end, expected):
    assert prorate(amount, start, end, *period) == expected


def test_exact_match_returns_full_amount():
    assert p(amount=3100, start=JAN_P[0], end=JAN_P[1]) == 3100
    # any period: exact match
    assert prorate(999, date(2024, 3, 1), date(2024, 3, 31),
                   date(2024, 3, 1), date(2024, 3, 31)) == 999


def test_period_spanning_year_boundary_uses_actual_days():
    # [2023-12-30, 2024-01-02) = 3 days, amount 300, cover 2 days -> 200
    assert prorate(300, date(2023, 12, 31), date(2024, 1, 2),
                   date(2023, 12, 30), date(2024, 1, 2)) == 200


# --- US2: clamping to the billing period ------------------------------------

def test_left_overlap_clamped():
    assert p(amount=3100, start=date(2023, 12, 20), end=date(2024, 1, 16)) == 1500


def test_right_overlap_clamped():
    assert p(amount=3100, start=date(2024, 1, 16), end=date(2024, 2, 10)) == 1600


def test_enclosing_interval_returns_full_amount():
    assert p(amount=3100, start=date(2023, 12, 20), end=date(2024, 2, 10)) == 3100


@pytest.mark.parametrize("start,end", [
    (date(2023, 12, 20), date(2024, 1, 1)),   # ends on period start
    (date(2024, 2, 1), date(2024, 2, 10)),    # starts on period end
    (date(2023, 11, 1), date(2023, 12, 1)),   # entirely before
    (date(2024, 3, 1), date(2024, 3, 15)),    # entirely after
])
def test_no_overlap_is_zero(start, end):
    assert p(amount=3100, start=start, end=end) == 0


def test_empty_service_interval_is_zero():
    assert p(amount=3100, start=date(2024, 1, 16), end=date(2024, 1, 16)) == 0


def test_one_day_period_whole_coverage():
    # [2024-01-01, 2024-01-02): covered day -> full; untouched -> zero
    assert prorate(100, date(2024, 1, 1), date(2024, 1, 2),
                   date(2024, 1, 1), date(2024, 1, 2)) == 100
    assert prorate(100, date(2024, 1, 2), date(2024, 1, 3),
                   date(2024, 1, 1), date(2024, 1, 2)) == 0


# --- US3: rounding and validation -------------------------------------------

def test_half_rounds_away_from_zero_positive():
    assert p(amount=101, start=date(2024, 1, 1), end=date(2024, 1, 2),
             period=(date(2024, 1, 1), date(2024, 1, 3))) == 51


def test_half_rounds_away_from_zero_negative():
    assert p(amount=-101, start=date(2024, 1, 1), end=date(2024, 1, 2),
             period=(date(2024, 1, 1), date(2024, 1, 3))) == -51


@pytest.mark.parametrize("amount,expected", [(100, 33), (101, 34)])
def test_three_day_period_rounding(amount, expected):
    assert p(amount=amount, start=date(2024, 1, 1), end=date(2024, 1, 2),
             period=(date(2024, 1, 1), date(2024, 1, 4))) == expected


def test_zero_amount_is_zero():
    assert p(amount=0, start=date(2024, 1, 10), end=date(2024, 1, 20)) == 0


def test_error_is_value_error_subclass():
    assert issubclass(ProrationError, ValueError)


@pytest.mark.parametrize("period_start,period_end", [
    (date(2024, 1, 1), date(2024, 1, 1)),   # zero-length period
    (date(2024, 1, 2), date(2024, 1, 1)),   # reversed period
])
def test_invalid_billing_period_rejected(period_start, period_end):
    with pytest.raises(ProrationError):
        prorate(3100, date(2024, 1, 5), date(2024, 1, 10),
                period_start, period_end)


@pytest.mark.parametrize("amount", [3100, 0])
@pytest.mark.parametrize("start,end", [
    (date(2024, 1, 5), date(2024, 1, 6)),         # empty request
    (date(2023, 12, 1), date(2023, 12, 2)),       # non-overlapping request
])
def test_invalid_billing_period_rejected_despite_shortcut(amount, start, end):
    # FR-008: rejection precedes zero-result shortcuts
    with pytest.raises(ProrationError):
        prorate(amount, start, end, date(2024, 1, 2), date(2024, 1, 1))


@pytest.mark.parametrize("start,end", [
    (date(2023, 12, 10), date(2023, 12, 5)),   # reversed, before period
    (date(2024, 2, 20), date(2024, 2, 10)),    # reversed, after period
])
def test_reversed_service_interval_rejected_outside_period(start, end):
    with pytest.raises(ProrationError):
        prorate(3100, start, end, *JAN_P)


def test_billing_period_validation_takes_precedence():
    # both intervals invalid -> billing-period error, not service-interval error
    with pytest.raises(ProrationError):
        prorate(3100, date(2024, 1, 10), date(2024, 1, 1),
                date(2024, 1, 2), date(2024, 1, 1))


def test_negative_charge_bounded_between_amount_and_zero():
    # credit: for negative amounts result stays within [monthly, 0]
    got = p(amount=-3100, start=date(2024, 1, 1), end=date(2024, 1, 16))
    assert got == -1500
    assert -3100 <= got <= 0
    assert p(amount=-3100, start=date(2023, 12, 20), end=date(2024, 1, 16)) == -1500
    assert p(amount=-3100, start=date(2024, 1, 5), end=date(2024, 1, 5)) == 0
