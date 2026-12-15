"""Test-first acceptance tests for the requirement change: newest-first ordering.

Targets specs/001-feature (spec.md, plan.md, contracts/list_tickets.md).
Covers the new keyword-only `newest_first` flag on `list_tickets`:
ordering behavior (US1), pagination under the new ordering (US2),
and optionality/compatibility (US3 + FR-001/FR-004/FR-008/FR-009).

These tests are written BEFORE the implementation and are expected to FAIL
against the current production code (app.py), which has no `newest_first`
parameter and no ordering-aware cursors.
"""

import base64
import json

import pytest

from app import list_tickets


def row(tid, priority, created, status="open"):
    return (tid, priority, created, status)


def walk(rows, page_size, status=None, newest_first=None):
    """Walk all pages via returned cursors; return flattened ids."""
    flat = []
    after = None
    while True:
        kwargs = {"after": after, "status": status}
        if newest_first is not None:
            kwargs["newest_first"] = newest_first
        ids, cur = list_tickets(rows, page_size, **kwargs)
        flat.extend(ids)
        if cur is None:
            break
        after = cur
    return flat


def legacy_cursor(priority, created_minute, ticket_id):
    """Craft a pre-change cursor (no `nf` field), per FR-009."""
    payload = json.dumps({"p": priority, "c": created_minute, "t": ticket_id})
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii")


# ---------------------------------------------------------------------------
# US1: newest-first ordering (FR-001, FR-002, FR-003)
# ---------------------------------------------------------------------------

class TestNewestFirstOrdering:
    ROWS = [
        row("T1", 2, 100, "open"),
        row("T2", 3, 99, "open"),
        row("T3", 2, 100, "closed"),
        row("T4", 2, 120, "open"),
    ]

    def test_contract_example_full_list(self):
        # Contract example: newest-first full ordering.
        ids, _ = list_tickets(self.ROWS, 10, newest_first=True)
        assert ids == ["T2", "T4", "T1", "T3"]

    def test_priority_desc_then_minute_desc(self):
        rows = [
            row("A", 1, 50),
            row("B", 3, 10),
            row("C", 2, 99),
            row("D", 2, 10),
            row("E", 3, 5),
        ]
        ids, _ = list_tickets(rows, 10, newest_first=True)
        # p3 first: E (m5) before B (m10)? No — m10 is later, B before E.
        assert ids == ["B", "E", "C", "D", "A"]

    def test_within_priority_reverse_of_default(self):
        rows = [row("X1", 2, 10), row("X2", 2, 20), row("X3", 2, 30)]
        default_ids, _ = list_tickets(rows, 10)
        nf_ids, _ = list_tickets(rows, 10, newest_first=True)
        assert default_ids == ["X1", "X2", "X3"]
        assert nf_ids == ["X3", "X2", "X1"]

    def test_tie_on_priority_and_minute_is_id_ascending(self):
        rows = [row("Z3", 2, 100), row("Z1", 2, 100), row("Z2", 2, 100)]
        ids, _ = list_tickets(rows, 10, newest_first=True)
        assert ids == ["Z1", "Z2", "Z3"]

    def test_mixed_priorities_with_ties(self):
        rows = [
            row("A", 2, 50),
            row("B", 1, 99),
            row("C", 2, 50),
            row("D", 2, 70),
        ]
        ids, _ = list_tickets(rows, 10, newest_first=True)
        # p2: D (m70) first, then A/C (m50, ID asc); then p1: B.
        assert ids == ["D", "A", "C", "B"]


# ---------------------------------------------------------------------------
# US1: optionality and keyword-only mechanics (FR-001, FR-004)
# ---------------------------------------------------------------------------

class TestFlagOptionality:
    ROWS = [
        row("T1", 2, 100, "open"),
        row("T2", 3, 99, "open"),
        row("T3", 2, 100, "closed"),
        row("T4", 2, 120, "open"),
    ]

    def test_keyword_only_cannot_be_positional(self):
        # `newest_first` must not be passable as the 5th positional argument.
        with pytest.raises(TypeError):
            list_tickets(self.ROWS, 3, None, None, True)

    def test_explicit_false_equals_omitted(self):
        ids_omitted, cur_omitted = list_tickets(self.ROWS, 3)
        ids_false, cur_false = list_tickets(self.ROWS, 3, newest_first=False)
        assert ids_false == ids_omitted
        assert cur_false == cur_omitted

    def test_omitted_flag_matches_documented_default(self):
        # Contract examples with the flag omitted — unchanged behavior.
        ids, cur = list_tickets(self.ROWS, 3)
        assert ids == ["T2", "T1", "T3"]
        assert cur is not None
        ids2, cur2 = list_tickets(self.ROWS, 3, after=cur)
        assert ids2 == ["T4"]
        assert cur2 is None


# ---------------------------------------------------------------------------
# US2: pagination continues in newest-first ordering (FR-005, FR-006, FR-007)
# ---------------------------------------------------------------------------

class TestNewestFirstPagination:
    def test_full_walk_matches_ordering_exactly_once(self):
        rows = [row(f"T{i:02d}", 5 - i // 3, 100 - i) for i in range(9)]
        expected = [
            r[0] for r in sorted(rows, key=lambda r: (-r[1], -r[2], r[0]))
        ]
        assert walk(rows, 2, newest_first=True) == expected
        assert len(set(expected)) == 9

    def test_cursor_chaining_no_skip_repeat_reorder(self):
        rows = [row(f"K{i}", 2, i) for i in range(10)]
        ids1, cur1 = list_tickets(rows, 4, newest_first=True)
        assert ids1 == ["K9", "K8", "K7", "K6"]
        ids2, cur2 = list_tickets(rows, 4, after=cur1, newest_first=True)
        assert ids2 == ["K5", "K4", "K3", "K2"]
        ids3, cur3 = list_tickets(rows, 4, after=cur2, newest_first=True)
        assert ids3 == ["K1", "K0"]
        assert cur3 is None

    def test_page_boundary_between_fully_tied_tickets(self):
        rows = [row(f"Z{i:02d}", 2, 100) for i in range(6)]
        ids1, cur1 = list_tickets(rows, 3, newest_first=True)
        ids2, cur2 = list_tickets(rows, 3, after=cur1, newest_first=True)
        # Tie-break is ID ascending in both orderings; boundary is stable.
        assert ids1 == ["Z00", "Z01", "Z02"]
        assert ids2 == ["Z03", "Z04", "Z05"]
        assert cur2 is None

    def test_status_filtered_walk(self):
        rows = [
            row("A", 2, 10, "open"),
            row("B", 3, 10, "closed"),
            row("C", 2, 20, "open"),
            row("D", 1, 10, "open"),
            row("E", 2, 30, "open"),
        ]
        flat = walk(rows, 1, status="open", newest_first=True)
        assert flat == ["E", "C", "A", "D"]

    def test_deleted_cursor_ticket_resume(self):
        rows = [row(f"R{i}", 1, i) for i in range(6)]
        _, cur = list_tickets(rows, 2, newest_first=True)  # after R5 (newest)
        remaining = [r for r in rows if r[0] not in ("R5", "R4")]
        ids, nxt = list_tickets(remaining, 2, after=cur, newest_first=True)
        # Resume from the recorded newest-first position; survivors only.
        assert ids == ["R3", "R2"]
        assert nxt is not None

    def test_empty_dataset_with_flag(self):
        ids, cur = list_tickets([], 5, newest_first=True)
        assert ids == []
        assert cur is None

    def test_unmatched_status_with_flag(self):
        rows = [row("A", 1, 1)]
        ids, cur = list_tickets(rows, 5, status="archived", newest_first=True)
        assert ids == []
        assert cur is None


# ---------------------------------------------------------------------------
# FR-008 / FR-009: cursor ordering match rules
# ---------------------------------------------------------------------------

class TestCursorOrderingMatch:
    ROWS = [
        row("T1", 2, 100, "open"),
        row("T2", 3, 99, "open"),
        row("T3", 2, 100, "closed"),
        row("T4", 2, 120, "open"),
    ]

    def test_newest_first_cursor_without_flag_rejected(self):
        _, cur = list_tickets(self.ROWS, 1, newest_first=True)
        with pytest.raises(ValueError):
            list_tickets(self.ROWS, 1, after=cur)

    def test_default_cursor_with_flag_rejected(self):
        _, cur = list_tickets(self.ROWS, 1)
        with pytest.raises(ValueError):
            list_tickets(self.ROWS, 1, after=cur, newest_first=True)

    def test_legacy_cursor_valid_without_flag(self):
        cur = legacy_cursor(2, 120, "T4")
        ids, nxt = list_tickets(self.ROWS, 10, after=cur)
        assert ids == ["T1", "T3"]
        assert nxt is None

    def test_legacy_cursor_valid_without_flag_status_filtered(self):
        cur = legacy_cursor(2, 120, "T4")
        ids, nxt = list_tickets(self.ROWS, 10, status="open", after=cur)
        assert ids == ["T1"]
        assert nxt is None

    def test_legacy_cursor_rejected_with_flag(self):
        cur = legacy_cursor(2, 120, "T4")
        with pytest.raises(ValueError):
            list_tickets(self.ROWS, 10, after=cur, newest_first=True)


# ---------------------------------------------------------------------------
# FR-010: error/edge surface unchanged when the flag is used
# ---------------------------------------------------------------------------

class TestErrorSurfaceWithFlag:
    def test_limit_zero_raises_with_flag(self):
        with pytest.raises(ValueError):
            list_tickets([row("A", 1, 1)], 0, newest_first=True)

    def test_malformed_cursor_raises_with_flag(self):
        with pytest.raises(ValueError):
            list_tickets([row("A", 1, 1)], 5, after="!!!bad!!!",
                         newest_first=True)

    def test_input_not_mutated_with_flag(self):
        rows = [row("B", 1, 2), row("A", 2, 1), row("C", 3, 3)]
        snapshot = [r for r in rows]
        list_tickets(rows, 2, newest_first=True)
        assert rows == snapshot
