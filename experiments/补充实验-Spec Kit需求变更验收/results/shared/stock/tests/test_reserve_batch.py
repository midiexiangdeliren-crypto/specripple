"""Behavior tests for app.reserve_batch against specs/001-feature/contracts/api.md.

Test-first: these tests target the public API of app.py and are expected to
FAIL while app.py still raises NotImplementedError.
"""

import copy

import pytest

from app import reserve_batch

VALID_STATUSES = {
    "reserved",
    "insufficient_stock",
    "already_handled",
    "invalid_request",
    "unknown_sku",
}


# ---------------------------------------------------------------------------
# User Story 1 - Reserve items for a batch of requests (T004, T005)
# ---------------------------------------------------------------------------


class TestUserStory1Reservation:
    def test_basic_reservation_reduces_stock(self):
        """US1 scenario 1: stock 10, request 6 -> reserved, remaining 4, reservation of 6."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10}, [("R1", "SKU1", 6)]
        )
        assert remaining == {"SKU1": 4}
        assert reservations == {"R1": ("SKU1", 6)}
        assert outcomes == [("R1", "reserved")]

    def test_competing_requests_first_come_first_served(self):
        """US1 scenario 2: requests for 7 then 5 against stock 10; only one succeeds, no oversell."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10}, [("R1", "SKU1", 7), ("R2", "SKU1", 5)]
        )
        # First-come-first-served: R1 wins with 7, leaving 3; R2 (5 > 3) fails.
        assert outcomes == [("R1", "reserved"), ("R2", "insufficient_stock")]
        assert remaining == {"SKU1": 3}
        assert reservations == {"R1": ("SKU1", 7)}
        assert all(qty >= 0 for qty in remaining.values())

    def test_zero_stock_fails_insufficient(self):
        """US1 scenario 3: stock 0 -> insufficient_stock, stock stays 0, no reservation."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 0}, [("R1", "SKU1", 1)]
        )
        assert outcomes == [("R1", "insufficient_stock")]
        assert remaining == {"SKU1": 0}
        assert reservations == {}

    def test_unknown_sku_fails_without_affecting_others(self):
        """US1 scenario 4: unknown SKU -> unknown_sku; other requests unaffected."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10},
            [("R1", "SKU-MISSING", 1), ("R2", "SKU1", 4)],
        )
        assert outcomes == [("R1", "unknown_sku"), ("R2", "reserved")]
        assert remaining == {"SKU1": 6}
        assert reservations == {"R2": ("SKU1", 4)}

    def test_request_for_exactly_full_remaining_stock_succeeds(self):
        """Edge case: request for exactly full remaining quantity succeeds, stock becomes 0."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 5}, [("R1", "SKU1", 5)]
        )
        assert outcomes == [("R1", "reserved")]
        assert remaining == {"SKU1": 0}
        assert reservations == {"R1": ("SKU1", 5)}

    def test_empty_batch_returns_current_state_unchanged(self):
        """Edge case: empty batch returns current stock, existing reservations, zero outcomes."""
        stock = {"SKU1": 7}
        existing = {"R0": ("SKU1", 2)}
        remaining, reservations, outcomes = reserve_batch(stock, [], existing=existing)
        assert remaining == {"SKU1": 7}
        assert reservations == {"R0": ("SKU1", 2)}
        assert outcomes == []


# ---------------------------------------------------------------------------
# User Story 2 - Idempotent retry of already-handled requests (T008, T009)
# ---------------------------------------------------------------------------


class TestUserStory2IdempotentRetry:
    def test_retried_successful_request_does_not_reserve_twice(self):
        """US2 scenario 1: R1 already processed; retrying R1 reduces nothing again (SC-002)."""
        stock = {"SKU1": 10}
        requests = [("R1", "SKU1", 6)]
        remaining1, reservations1, _ = reserve_batch(stock, requests)
        remaining2, reservations2, _ = reserve_batch(remaining1, requests)
        assert remaining2 == remaining1
        assert reservations2 == reservations1
        assert list(reservations2.values()).count(("SKU1", 6)) == 1

    def test_mixed_batch_retried_and_new_request(self):
        """US2 scenario 2: retried R1 is skipped as already handled; new R2 processed normally."""
        # First batch reserves R1.
        _, reservations1, _ = reserve_batch({"SKU1": 10}, [("R1", "SKU1", 6)])
        # Second batch retries R1 and adds new R2.
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10},
            [("R1", "SKU1", 6), ("R2", "SKU1", 3)],
            existing=reservations1,
        )
        assert outcomes == [("R1", "already_handled"), ("R2", "reserved")]
        assert remaining == {"SKU1": 1}  # only R2's 3 units deducted
        assert reservations == {
            "R1": ("SKU1", 6),
            "R2": ("SKU1", 3),
        }

    def test_retry_with_different_sku_quantity_still_already_handled(self):
        """Contract guarantee 4: retried id is already_handled regardless of SKU/quantity in the retry."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10, "SKU2": 10},
            [("R1", "SKU2", 9)],
            existing={"R1": ("SKU1", 6)},
        )
        assert outcomes == [("R1", "already_handled")]
        assert remaining == {"SKU1": 10, "SKU2": 10}
        assert reservations == {"R1": ("SKU1", 6)}

    def test_previously_failed_request_is_reevaluated_on_retry(self):
        """US2 scenario 3 / contract guarantee 5: failed id has no reservation and is re-evaluated."""
        # R1 fails against stock 3 (wants 5); no reservation exists for it.
        remaining1, reservations1, outcomes1 = reserve_batch(
            {"SKU1": 3}, [("R1", "SKU1", 5)]
        )
        assert outcomes1 == [("R1", "insufficient_stock")]
        assert reservations1 == {}
        # Retry R1 against larger stock: it is evaluated normally and succeeds.
        remaining2, reservations2, outcomes2 = reserve_batch(
            {"SKU1": 8}, [("R1", "SKU1", 5)]
        )
        assert outcomes2 == [("R1", "reserved")]
        assert remaining2 == {"SKU1": 3}
        assert reservations2 == {"R1": ("SKU1", 5)}


# ---------------------------------------------------------------------------
# User Story 3 - Complete results without input corruption (T011, T012)
# ---------------------------------------------------------------------------


class TestUserStory3ResultsAndPurity:
    def test_one_outcome_per_request_in_input_order(self):
        """US3 scenario 1 / FR-009 / SC-003: N requests yield N outcomes in input order."""
        requests = [
            ("R1", "SKU1", 2),
            ("R2", "SKU1", 99),  # insufficient
            ("R3", "SKU-MISSING", 1),  # unknown sku
            ("R4", "SKU2", 0),  # invalid quantity
            ("R5", "SKU2", 3),
        ]
        _, _, outcomes = reserve_batch(
            {"SKU1": 10, "SKU2": 5},
            requests,
            existing={"R5": ("SKU2", 3)},  # R5 already handled
        )
        assert len(outcomes) == len(requests) == 5
        assert [rid for rid, _ in outcomes] == ["R1", "R2", "R3", "R4", "R5"]
        for _, status in outcomes:
            assert status in VALID_STATUSES

    def test_caller_inputs_are_not_modified(self):
        """US3 scenario 2 / FR-007 / SC-004: inputs are byte-for-byte identical after the call."""
        stock = {"SKU1": 10, "SKU2": 5}
        requests = [("R1", "SKU1", 6), ("R2", "SKU2", 0), ("R3", "SKU-MISSING", 1)]
        existing = {"R0": ("SKU1", 2)}
        stock_copy = copy.deepcopy(stock)
        requests_copy = copy.deepcopy(requests)
        existing_copy = copy.deepcopy(existing)

        reserve_batch(stock, requests, existing=existing)

        assert stock == stock_copy
        assert requests == requests_copy
        assert existing == existing_copy

    def test_empty_or_missing_sku_and_noninteger_quantity_are_invalid(self):
        """FR-008 / quickstart scenario 7: empty SKU and non-integer quantity -> invalid_request."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10},
            [
                ("R1", "", 3),
                ("R2", "SKU1", 2.5),
                ("R3", "SKU1", 4),
            ],
        )
        assert outcomes == [
            ("R1", "invalid_request"),
            ("R2", "invalid_request"),
            ("R3", "reserved"),
        ]
        assert remaining == {"SKU1": 6}
        assert reservations == {"R3": ("SKU1", 4)}

    def test_return_shape_and_status_values(self):
        """Contract return-shape / FR-006 / FR-010: stock includes all SKUs with values >= 0;
        reservations combine pre-existing and new entries; statuses limited to the five names."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10, "SKU2": 4, "SKU3": 0},
            [("R1", "SKU1", 6), ("R2", "SKU2", 2)],
            existing={"R0": ("SKU3", 1)},
        )
        # remaining_stock includes all original SKUs, all values >= 0
        assert set(remaining.keys()) == {"SKU1", "SKU2", "SKU3"}
        assert all(isinstance(q, int) and q >= 0 for q in remaining.values())
        # reservations combine pre-existing and new entries
        assert reservations == {
            "R0": ("SKU3", 1),
            "R1": ("SKU1", 6),
            "R2": ("SKU2", 2),
        }
        # statuses limited to the contract's five values
        assert outcomes == [("R1", "reserved"), ("R2", "reserved")]
        for _, status in outcomes:
            assert status in VALID_STATUSES

    def test_invalid_quantity_reserves_nothing_and_does_not_affect_others(self):
        """FR-008 / edge case: zero or negative quantity -> invalid_request; others unaffected."""
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10},
            [("R1", "SKU1", 0), ("R2", "SKU1", 4), ("R3", "SKU1", -2)],
        )
        assert outcomes == [
            ("R1", "invalid_request"),
            ("R2", "reserved"),
            ("R3", "invalid_request"),
        ]
        assert remaining == {"SKU1": 6}
        assert reservations == {"R2": ("SKU1", 4)}


# ---------------------------------------------------------------------------
# Contract examples (api.md) and no-oversell invariant (FR-003 / SC-001)
# ---------------------------------------------------------------------------


class TestContractExamples:
    def test_contract_example_competing_requests(self):
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10},
            [("R1", "SKU1", 6), ("R2", "SKU1", 5)],
        )
        assert remaining == {"SKU1": 4}
        assert reservations == {"R1": ("SKU1", 6)}
        assert outcomes == [("R1", "reserved"), ("R2", "insufficient_stock")]

    def test_contract_example_retry_via_existing(self):
        remaining, reservations, outcomes = reserve_batch(
            {"SKU1": 10},
            [("R1", "SKU1", 6)],
            existing={"R1": ("SKU1", 6)},
        )
        assert outcomes == [("R1", "already_handled")]
        assert remaining == {"SKU1": 10}
        assert reservations == {"R1": ("SKU1", 6)}

    @pytest.mark.parametrize("seed", range(20))
    def test_no_oversell_under_competing_batches(self, seed):
        """SC-001 / FR-003: no SKU ever goes negative regardless of batch composition."""
        stock = {"A": 7, "B": 3}
        requests = [
            (f"R{i}", "AB"[i % 2], (i % 5) + 1) for i in range(12)
        ]
        remaining, reservations, outcomes = reserve_batch(stock, requests)
        assert all(q >= 0 for q in remaining.values())
        assert len(outcomes) == len(requests)
        # Every reservation must correspond to a 'reserved' outcome id.
        reserved_ids = {rid for rid, status in outcomes if status == "reserved"}
        assert reserved_ids == set(reservations.keys())
