"""Tests for proration of partial billing periods (inclusive day counting)."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from pricing.proration import prorate


def round_half_up(price: int, billable_days: int, period_days: int) -> int:
    """Reference helper: compute the expected charge per data-model.md."""
    raw = Decimal(price) * Decimal(billable_days) / Decimal(period_days)
    return int(raw.quantize(Decimal(1), rounding=ROUND_HALF_UP))


# --- User Story 1: partial-period proportional charge -----------------------

def test_full_period_returns_the_monthly_amount():
    assert prorate(3100, date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 1), date(2026, 1, 31)) == 3100


def test_half_of_january():
    # Inclusive: 2026-01-01..2026-01-15 = 15 of 31 days (quickstart scenario 2)
    assert prorate(3100, date(2026, 1, 1), date(2026, 1, 15), date(2026, 1, 1), date(2026, 1, 31)) == 1500


def test_interval_ending_at_period_end():
    # Last 10 days: 22..31 inclusive -> 3100 * 10/31 = 1000
    assert prorate(3100, date(2026, 1, 22), date(2026, 1, 31), date(2026, 1, 1), date(2026, 1, 31)) == 1000


def test_interval_fully_inside_period():
    # 10..19 inclusive = 10 days (quickstart scenario 3)
    assert prorate(3100, date(2026, 1, 10), date(2026, 1, 19), date(2026, 1, 1), date(2026, 1, 31)) == 1000


def test_single_day_interval():
    assert prorate(3100, date(2026, 1, 15), date(2026, 1, 15), date(2026, 1, 1), date(2026, 1, 31)) == 100


def test_leap_year_february():
    # 29-day period, 10 days -> 2900 * 10/29 (quickstart scenario 9)
    assert prorate(2900, date(2028, 2, 1), date(2028, 2, 10), date(2028, 2, 1), date(2028, 2, 29)) == 1000


def test_28_day_period():
    # 2026-02 has 28 days; 7 days -> 2800 * 7/28 = 700
    assert prorate(2800, date(2026, 2, 1), date(2026, 2, 7), date(2026, 2, 1), date(2026, 2, 28)) == 700


def test_30_day_period():
    assert prorate(3000, date(2026, 4, 1), date(2026, 4, 15), date(2026, 4, 1), date(2026, 4, 30)) == 1500


# --- Rounding (FR-007) -------------------------------------------------------

def test_rounding_half_up_to_whole_minor_unit():
    # 1 minor unit over a 2-day period, 1 day -> 0.5 -> rounds half-up to 1
    assert prorate(1, date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 2)) == 1


def test_rounding_half_down_case_rounds_up():
    # 11 minor units, 1 of 2 days -> 5.5 -> 6 (half-up)
    assert prorate(11, date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 2)) == 6


def test_result_is_int_and_matches_reference_helper():
    result = prorate(3100, date(2026, 1, 1), date(2026, 1, 7), date(2026, 1, 1), date(2026, 1, 31))
    assert isinstance(result, int)
    assert result == round_half_up(3100, 7, 31)


# --- User Story 2: clamping --------------------------------------------------

def test_clamp_start_before_period():
    # quickstart scenario 4: billable 1/1..1/15 -> 1500
    assert prorate(3100, date(2025, 12, 25), date(2026, 1, 15), date(2026, 1, 1), date(2026, 1, 31)) == 1500


def test_clamp_end_after_period():
    assert prorate(3100, date(2026, 1, 22), date(2026, 2, 10), date(2026, 1, 1), date(2026, 1, 31)) == 1000


def test_clamp_both_ends_full_period():
    # quickstart scenario 5
    assert prorate(3100, date(2025, 12, 20), date(2026, 2, 10), date(2026, 1, 1), date(2026, 1, 31)) == 3100


def test_charge_never_exceeds_monthly():
    assert prorate(3100, date(2025, 1, 1), date(2027, 1, 1), date(2026, 1, 1), date(2026, 1, 31)) == 3100


# --- User Story 3: zero-charge paths ----------------------------------------

def test_non_overlap_before_period():
    # quickstart scenario 6
    assert prorate(3100, date(2025, 12, 1), date(2025, 12, 31), date(2026, 1, 1), date(2026, 1, 31)) == 0


def test_non_overlap_after_period():
    # quickstart scenario 7
    assert prorate(3100, date(2026, 2, 1), date(2026, 2, 28), date(2026, 1, 1), date(2026, 1, 31)) == 0


def test_inverted_interval_returns_zero():
    # quickstart scenario 8
    assert prorate(3100, date(2026, 1, 20), date(2026, 1, 10), date(2026, 1, 1), date(2026, 1, 31)) == 0


def test_zero_price():
    assert prorate(0, date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 1), date(2026, 1, 31)) == 0


def test_degenerate_period_covered():
    assert prorate(3100, date(2026, 1, 15), date(2026, 1, 15), date(2026, 1, 15), date(2026, 1, 15)) == 3100


def test_degenerate_period_not_covered():
    assert prorate(3100, date(2026, 1, 14), date(2026, 1, 16), date(2026, 1, 20), date(2026, 1, 20)) == 0


def test_invalid_period_returns_zero():
    assert prorate(3100, date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 31), date(2026, 1, 1)) == 0


# --- Invariants (SC-003) -----------------------------------------------------

def test_disjoint_intervals_sum_to_full_price():
    charges = [
        prorate(3100, date(2026, 1, 1), date(2026, 1, 10), date(2026, 1, 1), date(2026, 1, 31)),
        prorate(3100, date(2026, 1, 11), date(2026, 1, 20), date(2026, 1, 1), date(2026, 1, 31)),
        prorate(3100, date(2026, 1, 21), date(2026, 1, 31), date(2026, 1, 1), date(2026, 1, 31)),
    ]
    assert charges == [1000, 1000, 1100]
    assert sum(charges) == 3100
