"""Test-first cases for the minimum_stock change (specs/001-feature).

Targets the amended contract in specs/001-feature/contracts/api.md:
reserve_batch(stock, requests, existing=None, *, minimum_stock=None).

These tests are written BEFORE implementation. Cases that require the new
behaviour are expected to FAIL against the current app.py (which does not
accept minimum_stock); cases covering preserved original behaviour are
expected to PASS already.
"""

import copy

import pytest

from app import reserve_batch


# ---------------------------------------------------------------------------
# US1 - Floors honored during batch processing
# ---------------------------------------------------------------------------


class TestFloorsHonored:
    def test_reservation_within_floor_succeeds(self):
        """US1 scenario 1: stock 10, floor 3, request 6 -> reserved, remaining 4 (4 >= 3)."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10}, [("R1", "SKU1", 6)], minimum_stock={"SKU1": 3}
        )
        assert remaining == {"SKU1": 4}
        assert reservations == {"R1": ("SKU1", 6)}
        assert outcomes == [("R1", "reserved")]

    def test_floor_breach_rejected_with_insufficient_stock(self):
        """US1 scenario 2: stock 10, floor 3, request 8 -> insufficient_stock (2 < 3), stock stays 10, no reservation."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10}, [("R1", "SKU1", 8)], minimum_stock={"SKU1": 3}
        )
        assert outcomes == [("R1", "insufficient_stock")]
        assert remaining == {"SKU1": 10}
        assert reservations == {}

    def test_competing_requests_first_breaches_second_succeeds(self):
        """US1 scenario 3: requests 8 then 5 with floor 3 -> first rejected, second reserved, remaining 5."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10},
            [("R1", "SKU1", 8), ("R2", "SKU1", 5)],
            minimum_stock={"SKU1": 3},
        )
        assert outcomes == [("R1", "insufficient_stock"), ("R2", "reserved")]
        assert remaining == {"SKU1": 5}
        assert reservations == {"R2": ("SKU1", 5)}

    def test_unfloored_sku_unchanged_and_drawable_to_zero(self):
        """US1 scenario 4: SKU absent from the floor mapping behaves as before, down to zero."""
        remaining, reservations, outcomes = reserve_batch(
            {"A": 5, "B": 5},
            [("R1", "A", 5)],
            minimum_stock={"B": 2},
        )
        assert outcomes == [("R1", "reserved")]
        assert remaining == {"A": 0, "B": 5}
        assert reservations == {"R1": ("A", 5)}

    def test_zero_floor_permits_full_depletion(self):
        """US1 scenario 5: floor 0 is valid and adds no restriction beyond non-negativity."""
        remaining, reservations, outcomes = reserve_batch(
            {"A": 5, "B": 5},
            [("R1", "A", 5)],
            minimum_stock={"A": 0},
        )
        assert outcomes == [("R1", "reserved")]
        assert remaining == {"A": 0, "B": 5}

    def test_floor_equal_to_remaining_stock_locks_sku(self):
        """Edge: floor == remaining stock -> any positive request is insufficient_stock."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 4},
            [("R1", "SKU1", 1), ("R2", "SKU1", 4)],
            minimum_stock={"SKU1": 4},
        )
        assert outcomes == [
            ("R1", "insufficient_stock"),
            ("R2", "insufficient_stock"),
        ]
        assert remaining == {"SKU1": 4}
        assert reservations == {}

    def test_floor_above_remaining_stock_also_locks_sku(self):
        """Edge: floor > remaining stock -> same rejection, no error for the floor itself."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 2},
            [("R1", "SKU1", 1)],
            minimum_stock={"SKU1": 9},
        )
        assert outcomes == [("R1", "insufficient_stock")]
        assert remaining == {"SKU1": 2}
        assert reservations == {}

    def test_inert_floor_entry_for_sku_not_in_stock(self):
        """Edge: floor for an unknown SKU is permitted but inert; unknown_sku preserved."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 5},
            [("R1", "SKU-MISSING", 1)],
            minimum_stock={"SKU-MISSING": 3},
        )
        assert outcomes == [("R1", "unknown_sku")]
        assert remaining == {"SKU1": 5}
        assert reservations == {}

    def test_floor_check_never_fires_for_earlier_rejections(self):
        """Edge: invalid_request / unknown_sku / already_handled statuses unchanged in a floored batch."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10, "SKU2": 10},
            [
                ("R1", "", 3),  # invalid_request
                ("R2", "SKU1", 0),  # invalid_request (zero quantity)
                ("R3", "SKU-MISSING", 1),  # unknown_sku
                ("R4", "SKU1", 2),  # already_handled via existing
                ("R5", "SKU2", 4),  # reserved (within floor)
            ],
            existing={"R4": ("SKU1", 2)},
            minimum_stock={"SKU1": 5, "SKU2": 3},
        )
        assert outcomes == [
            ("R1", "invalid_request"),
            ("R2", "invalid_request"),
            ("R3", "unknown_sku"),
            ("R4", "already_handled"),
            ("R5", "reserved"),
        ]
        assert remaining == {"SKU1": 10, "SKU2": 6}
        assert reservations == {"R4": ("SKU1", 2), "R5": ("SKU2", 4)}

    def test_floor_evaluated_against_working_stock_within_batch(self):
        """Edge: floors are checked per request against current remaining stock; earlier requests consume first."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10},
            [("R1", "SKU1", 5), ("R2", "SKU1", 4)],
            minimum_stock={"SKU1": 3},
        )
        # R1: 10-5=5 >= 3 -> reserved (remaining 5). R2: 5-4=1 < 3 -> rejected.
        assert outcomes == [("R1", "reserved"), ("R2", "insufficient_stock")]
        assert remaining == {"SKU1": 5}
        assert reservations == {"R1": ("SKU1", 5)}


# ---------------------------------------------------------------------------
# US2 - Invalid floor configuration rejected up front
# ---------------------------------------------------------------------------


class TestFloorValidation:
    @pytest.mark.parametrize("bad_floor", [-1, -100, 2.5, 1.0, "3", None, True, False])
    def test_invalid_floor_values_raise_before_processing(self, bad_floor):
        """US2: negative / fractional / non-integer / boolean floors raise ValueError up front."""
        stock = {"SKU1": 10}
        requests = [("R1", "SKU1", 6)]
        stock_copy = copy.deepcopy(stock)
        requests_copy = copy.deepcopy(requests)

        with pytest.raises(ValueError):
            reserve_batch(stock, requests, minimum_stock={"SKU1": bad_floor})

        # Zero side effects: no outcomes consumed anything, inputs untouched.
        assert stock == stock_copy
        assert requests == requests_copy

    def test_invalid_floor_leaves_no_reservation_and_stock_untouched(self):
        """US2 / SC-008: a rejected misconfigured call cannot half-apply."""
        remaining = None
        with pytest.raises(ValueError):
            remaining, _, _ = reserve_batch(
                {"SKU1": 10}, [("R1", "SKU1", 6)], minimum_stock={"SKU1": -5}
            )
        assert remaining is None

    def test_all_valid_values_including_zero_process_normally(self):
        """US2 scenario 3: a mapping of all-valid floors (including 0) proceeds normally."""
        remaining, reservations, outcomes = reserve_batch(
            {"A": 10, "B": 4},
            [("R1", "A", 6), ("R2", "B", 4)],
            minimum_stock={"A": 3, "B": 0},
        )
        assert outcomes == [("R1", "reserved"), ("R2", "reserved")]
        assert remaining == {"A": 4, "B": 0}


# ---------------------------------------------------------------------------
# US3 - Optional by default
# ---------------------------------------------------------------------------


class TestOptionality:
    def test_keyword_only_option_omitted_preserves_original_behaviour(self):
        """US3: omitting minimum_stock yields the documented original results."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10}, [("R1", "SKU1", 6)]
        )
        assert remaining == {"SKU1": 4}
        assert reservations == {"R1": ("SKU1", 6)}
        assert outcomes == [("R1", "reserved")]

    def test_none_behaves_like_omitted(self):
        """US3: minimum_stock=None is equivalent to omitting the option."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10}, [("R1", "SKU1", 6)], minimum_stock=None
        )
        assert remaining == {"SKU1": 4}
        assert reservations == {"R1": ("SKU1", 6)}
        assert outcomes == [("R1", "reserved")]

    def test_empty_mapping_behaves_like_no_floors(self):
        """US3: {} treats every SKU as unfloored (full depletion allowed)."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10}, [("R1", "SKU1", 10)], minimum_stock={}
        )
        assert outcomes == [("R1", "reserved")]
        assert remaining == {"SKU1": 0}

    def test_option_is_keyword_only(self):
        """US3 / FR-011: minimum_stock is keyword-only and cannot be passed positionally."""
        with pytest.raises(TypeError):
            reserve_batch({"SKU1": 10}, [("R1", "SKU1", 6)], None, {"SKU1": 3})

    def test_retry_via_existing_still_works_without_floors(self):
        """US3: original retry behaviour (existing reservations) unchanged when option omitted."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10}, [("R1", "SKU1", 6)], existing={"R1": ("SKU1", 6)}
        )
        assert outcomes == [("R1", "already_handled")]
        assert remaining == {"SKU1": 10}
        assert reservations == {"R1": ("SKU1", 6)}

    def test_empty_batch_with_floors_returns_state_unchanged(self):
        """US3: empty batch with a floor mapping returns current state and zero outcomes."""
        stock = {"SKU1": 7}
        existing = {"R0": ("SKU1", 2)}
        remaining, reservations, outcomes = reserve_batch(
            stock, [], existing=existing, minimum_stock={"SKU1": 3}
        )
        assert remaining == {"SKU1": 7}
        assert reservations == {"R0": ("SKU1", 2)}
        assert outcomes == []

    def test_floor_mapping_is_never_mutated(self):
        """FR-018: the caller-owned floor mapping is byte-identical after any call."""
        floors = {"SKU1": 3, "SKU-MISSING": 1, "A": 0}
        floors_copy = copy.deepcopy(floors)
        reserve_batch(
            {"SKU1": 10, "A": 5},
            [("R1", "SKU1", 6), ("R2", "A", 5)],
            minimum_stock=floors,
        )
        assert floors == floors_copy

    def test_floor_mapping_not_mutated_even_when_call_raises(self):
        """FR-018 on the failure path: invalid floors raise without mutating the mapping."""
        floors = {"SKU1": -1}
        with pytest.raises(ValueError):
            reserve_batch({"SKU1": 10}, [("R1", "SKU1", 6)], minimum_stock=floors)
        assert floors == {"SKU1": -1}
