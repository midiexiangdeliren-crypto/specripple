"""Acceptance tests for app.py::list_tickets — Ticket Queue Cursor Pagination.

Behavior tests against the public API only (black-box), per
specs/001-feature/contracts/list_tickets.md and spec.md user stories.

Row shape: (ticket_id, priority, created_minute, status).
Expected total order: priority desc, created_minute asc, ticket_id asc.
"""

import pytest

from app import list_tickets


def row(tid, priority, created, status="open"):
    return (tid, priority, created, status)


def walk(rows, page_size, status=None):
    """Walk all pages via returned cursors; return (pages, cursors)."""
    pages = []
    cursors = []
    after = None
    while True:
        ids, cur = list_tickets(rows, page_size, after=after, status=status)
        pages.append(ids)
        cursors.append(cur)
        if cur is None:
            break
        after = cur
    return pages, cursors


# ---------------------------------------------------------------------------
# User Story 1: ordering, first page, cursor chaining, page boundaries
# ---------------------------------------------------------------------------

class TestOrderingAndFirstPage:
    def test_priority_desc_then_created_asc(self):
        rows = [
            row("A", 1, 50),
            row("B", 3, 10),
            row("C", 2, 99),
            row("D", 2, 10),
            row("E", 3, 5),
        ]
        ids, cur = list_tickets(rows, 10)
        assert ids == ["E", "B", "D", "C", "A"]
        assert cur is None

    def test_first_page_contents_and_cursor(self):
        rows = [
            row("T1", 2, 100),
            row("T2", 3, 99),
            row("T3", 1, 100),
            row("T4", 2, 50),
        ]
        ids, cur = list_tickets(rows, 2)
        # Order: T2 (p3), T4 (p2, m50), T1 (p2, m100), T3 (p1)
        assert ids == ["T2", "T4"]
        assert cur is not None

    def test_all_statuses_included_without_filter(self):
        rows = [
            row("A", 1, 10, "open"),
            row("B", 2, 10, "closed"),
            row("C", 3, 10, "in_progress"),
        ]
        ids, _ = list_tickets(rows, 10)
        assert ids == ["C", "B", "A"]


class TestCursorChaining:
    def test_no_skip_repeat_reorder(self):
        rows = [row(f"T{i:02d}", 5 - i // 2, 100 - i) for i in range(7)]
        pages, _ = walk(rows, 3)
        assert [p for page in pages for p in page] == [
            r[0] for r in sorted(rows, key=lambda r: (-r[1], r[2], r[0]))
        ]
        assert len(pages) == 3  # 3 + 3 + 1

    def test_cursor_resumes_exactly_at_previous_end(self):
        rows = [row(f"K{i}", 2, i) for i in range(10)]
        ids1, cur1 = list_tickets(rows, 4)
        assert ids1 == ["K0", "K1", "K2", "K3"]
        ids2, cur2 = list_tickets(rows, 4, after=cur1)
        assert ids2 == ["K4", "K5", "K6", "K7"]
        ids3, cur3 = list_tickets(rows, 4, after=cur2)
        assert ids3 == ["K8", "K9"]
        assert cur3 is None


class TestPageBoundaries:
    def test_exact_multiple_last_page_has_no_cursor(self):
        rows = [row(f"M{i}", 1, i) for i in range(6)]
        ids, cur = list_tickets(rows, 3, after=None)
        ids2, cur2 = list_tickets(rows, 3, after=cur)
        assert ids == ["M0", "M1", "M2"]
        assert cur is not None
        assert ids2 == ["M3", "M4", "M5"]
        assert cur2 is None

    def test_further_request_after_end_yields_empty(self):
        rows = [row(f"M{i}", 1, i) for i in range(6)]
        _, cur = list_tickets(rows, 3)
        _, cur2 = list_tickets(rows, 3, after=cur)
        ids3, cur3 = list_tickets(rows, 3, after=cur2)
        assert ids3 == []
        assert cur3 is None

    def test_page_size_exceeds_remaining(self):
        rows = [row(f"N{i}", 1, i) for i in range(4)]
        ids, cur = list_tickets(rows, 10)
        assert ids == ["N0", "N1", "N2", "N3"]
        assert cur is None

    def test_default_page_size_applied_when_limit_none(self):
        rows = [row(f"D{i}", 1, i) for i in range(25)]
        ids, cur = list_tickets(rows, None)
        assert len(ids) == 20
        assert cur is not None
        ids2, cur2 = list_tickets(rows, None, after=cur)
        assert len(ids2) == 5
        assert cur2 is None


class TestValidationAndEdgeCases:
    def test_limit_zero_raises(self):
        with pytest.raises(ValueError):
            list_tickets([row("A", 1, 1)], 0)

    def test_negative_limit_raises(self):
        with pytest.raises(ValueError):
            list_tickets([row("A", 1, 1)], -3)

    def test_malformed_cursor_raises(self):
        with pytest.raises(ValueError):
            list_tickets([row("A", 1, 1)], 5, after="!!!not-a-cursor!!!")

    def test_empty_dataset(self):
        ids, cur = list_tickets([], 5)
        assert ids == []
        assert cur is None

    def test_input_not_mutated(self):
        rows = [row("B", 1, 2), row("A", 2, 1), row("C", 3, 3)]
        snapshot = [r for r in rows]
        list_tickets(rows, 2)
        assert rows == snapshot
        assert isinstance(rows, list)


# ---------------------------------------------------------------------------
# User Story 2: status filtering
# ---------------------------------------------------------------------------

class TestStatusFilter:
    ROWS = [
        row("A", 2, 10, "open"),
        row("B", 3, 10, "closed"),
        row("C", 2, 20, "open"),
        row("D", 1, 10, "open"),
        row("E", 4, 10, "closed"),
    ]

    def test_only_matching_status_on_every_page(self):
        pages, _ = walk(self.ROWS, 2, status="open")
        for page in pages:
            for tid in page:
                assert tid in {"A", "C", "D"}
        assert [p for page in pages for p in page] == ["A", "C", "D"]

    def test_filtered_ordering_follows_us1_rules(self):
        ids, _ = list_tickets(self.ROWS, 10, status="open")
        assert ids == ["A", "C", "D"]

    def test_cursor_continues_within_filtered_set(self):
        ids1, cur1 = list_tickets(self.ROWS, 1, status="open")
        assert ids1 == ["A"]
        assert cur1 is not None
        ids2, cur2 = list_tickets(self.ROWS, 1, status="open", after=cur1)
        assert ids2 == ["C"]
        ids3, cur3 = list_tickets(self.ROWS, 1, status="open", after=cur2)
        assert ids3 == ["D"]
        assert cur3 is None

    def test_unmatched_status_is_empty_not_error(self):
        ids, cur = list_tickets(self.ROWS, 5, status="archived")
        assert ids == []
        assert cur is None

    def test_status_none_includes_all(self):
        ids, _ = list_tickets(self.ROWS, 10)
        assert ids == ["E", "B", "A", "C", "D"]

    def test_empty_filter_with_empty_dataset(self):
        ids, cur = list_tickets([], 5, status="open")
        assert ids == []
        assert cur is None


# ---------------------------------------------------------------------------
# User Story 3: deterministic ties on (priority, created_minute)
# ---------------------------------------------------------------------------

class TestTieDeterminism:
    def make_tied_rows(self):
        # 12 tickets all sharing priority 2 and created_minute 100.
        return [row(f"Z{i:02d}", 2, 100) for i in range(12)]

    def test_identical_page_sequence_on_repeat(self):
        rows = self.make_tied_rows()
        seqs = []
        for _ in range(3):
            # Shuffle input order each run to prove no reliance on input order.
            shuffled = list(reversed(rows[3:])) + rows[:3]
            pages, _ = walk(shuffled, 5)
            seqs.append([p for page in pages for p in page])
        assert seqs[0] == seqs[1] == seqs[2]
        assert seqs[0] == [f"Z{i:02d}" for i in range(12)]

    def test_each_ticket_exactly_once(self):
        rows = self.make_tied_rows()
        pages, _ = walk(rows, 5)
        flat = [p for page in pages for p in page]
        assert len(flat) == 12
        assert len(set(flat)) == 12
        assert set(flat) == {r[0] for r in rows}

    def test_page_boundary_stable_between_tied_tickets(self):
        rows = self.make_tied_rows()
        ids1, cur1 = list_tickets(rows, 5)
        ids1_again, cur1_again = list_tickets(rows, 5)
        assert ids1 == ids1_again
        assert cur1 == cur1_again
        ids2, _ = list_tickets(rows, 5, after=cur1)
        assert not set(ids1) & set(ids2)  # no ticket repeats across boundary
        assert ids2 == [f"Z{i:02d}" for i in range(5, 12)]

    def test_deleted_cursor_ticket_resumes_safely(self):
        rows = [row(f"R{i}", 1, i) for i in range(6)]
        _, cur = list_tickets(rows, 2)  # cursor after R1
        remaining = [r for r in rows if r[0] not in ("R0", "R1")]  # R1 deleted
        ids, nxt = list_tickets(remaining, 2, after=cur)
        # Resume by position: next surviving rows after the cursor's key.
        assert ids == ["R2", "R3"]
        assert nxt is not None

    def test_new_higher_priority_ticket_no_duplicates(self):
        rows = [row(f"P{i}", 1, i) for i in range(6)]
        ids1, cur = list_tickets(rows, 2)
        assert ids1 == ["P0", "P1"]
        rows_plus = rows + [row("PNEW", 9, 0)]  # arrives between requests
        ids2, _ = list_tickets(rows_plus, 2, after=cur)
        assert ids2 == ["P2", "P3"]
