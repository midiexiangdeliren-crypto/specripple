"""Acceptance tests for app.summarize (specs/001-feature).

Maps to quickstart.md scenarios S1-S12 / spec acceptance scenarios
US1-1..US1-4, US2, US3, US4. Event row: (event_id, user, kind, minute).
Window [start, end] is inclusive at both bounds.
"""

import json

import pytest

from app import summarize


def json_of(summary):
    """Byte-identical comparison form per contracts/summarize.md (SC-002)."""
    return json.dumps(summary, sort_keys=True)


# ---------------------------------------------------------------------------
# User Story 1 - Count events per user and kind within a window (S1-S4)
# ---------------------------------------------------------------------------


class TestUserStory1WindowAndCounts:
    def test_inclusive_bounds_window_filtering(self):
        """S1 / US1-1 (FR-001): minutes 0 and 10 are inside [0, 10]; 15 is not."""
        events = [
            ("e1", "alice", "login", 0),   # at start bound -> in
            ("e2", "alice", "logout", 10),  # at end bound -> in
            ("e3", "bob", "login", 15),     # out of window -> ignored
        ]
        assert summarize(events, 0, 10) == {
            "alice": {"login": 1, "logout": 1}
        }

    def test_per_user_per_kind_counts(self):
        """S2 / US1-2 (FR-002): separate count per kind within each user."""
        events = [
            ("e1", "alice", "login", 1),
            ("e2", "alice", "login", 2),
            ("e3", "alice", "logout", 3),
            ("e4", "bob", "login", 4),
        ]
        assert summarize(events, 0, 10) == {
            "alice": {"login": 2, "logout": 1},
            "bob": {"login": 1},
        }

    def test_user_with_no_in_window_events_absent(self):
        """S3 / US1-3 (FR-009): zero-count users never appear in the result."""
        events = [
            ("e1", "alice", "login", 5),
            ("e2", "dave", "login", 50),  # dave has nothing in window
        ]
        summary = summarize(events, 0, 10)
        assert summary == {"alice": {"login": 1}}
        assert "dave" not in summary

    def test_empty_input_returns_empty_summary(self):
        """S4 / US1-4 (FR-008): empty batch -> {}."""
        assert summarize([], 0, 10) == {}

    def test_no_event_in_window_returns_empty_summary(self):
        """FR-008: well-formed events but none inside the window -> {}."""
        events = [("e1", "alice", "login", 15)]
        assert summarize(events, 0, 10) == {}

    def test_contract_example_mixed_batch(self):
        """Example block of contracts/summarize.md."""
        events = [
            ("e1", "alice", "login", 5),
            ("e1", "alice", "login", 5),  # duplicate ID -> ignored
            ("e2", "alice", "logout", 7),
            ("e3", "bob", "login", 20),   # out of window -> ignored
        ]
        assert summarize(events, 0, 10) == {"alice": {"login": 1, "logout": 1}}

    def test_inverted_window_returns_empty_summary(self):
        """S10 (Edge): start > end -> empty window -> {}."""
        events = [("e1", "carol", "login", 3), ("e2", "alice", "login", 5)]
        assert summarize(events, 10, 0) == {}

    def test_single_minute_window_start_equals_end(self):
        """S11 (Edge): start == end == 5 counts only minute-5 events."""
        events = [
            ("e1", "alice", "login", 4),  # before
            ("e2", "alice", "login", 5),  # exactly at the bound -> in
            ("e3", "bob", "login", 6),    # after
        ]
        assert summarize(events, 5, 5) == {"alice": {"login": 1}}


# ---------------------------------------------------------------------------
# User Story 2 - Tolerate out-of-order arrival (S5)
# ---------------------------------------------------------------------------


class TestUserStory2OrderIndependence:
    EVENTS = [
        ("e1", "alice", "login", 5),
        ("e2", "bob", "logout", 2),
        ("e3", "alice", "logout", 9),
        ("e4", "bob", "login", 7),
        ("e5", "carol", "login", 0),
    ]

    def test_shuffled_order_yields_identical_summary(self):
        """S5 / US2-1 (FR-005, SC-002): any arrival order, identical result."""
        chronological = list(self.EVENTS)
        shuffled = [
            self.EVENTS[3],
            self.EVENTS[0],
            self.EVENTS[4],
            self.EVENTS[2],
            self.EVENTS[1],
        ]
        assert json_of(summarize(chronological, 0, 10)) == json_of(
            summarize(shuffled, 0, 10)
        )
        assert summarize(chronological, 0, 10) == summarize(shuffled, 0, 10)

    def test_in_window_event_arriving_after_later_events_counted(self):
        """S5 / US2-2: a minute-5 event delivered after minute-9 events counts."""
        events = [
            ("e2", "alice", "logout", 9),  # later timestamp arrives first
            ("e1", "alice", "login", 5),   # earlier timestamp arrives last
        ]
        assert summarize(events, 0, 10) == {"alice": {"login": 1, "logout": 1}}


# ---------------------------------------------------------------------------
# User Story 3 - De-duplicate events by ID (S6, S7, S12)
# ---------------------------------------------------------------------------


class TestUserStory3Deduplication:
    def test_duplicate_id_counted_exactly_once(self):
        """S6 / US3-1 (FR-003, SC-004): repeated ID contributes once, any N."""
        events = [("e1", "alice", "login", 5)] * 5
        assert summarize(events, 0, 10) == {"alice": {"login": 1}}

    def test_readding_present_id_changes_nothing(self):
        """SC-004: adding duplicates to a valid batch changes no count."""
        base = [
            ("e1", "alice", "login", 5),
            ("e2", "bob", "logout", 6),
        ]
        with_dupes = base + [("e1", "alice", "login", 5), ("e2", "bob", "logout", 6)]
        assert summarize(base, 0, 10) == summarize(with_dupes, 0, 10)

    def test_distinct_ids_with_identical_content_both_counted(self):
        """S7 / US3-2: different IDs, same user/kind/minute -> two events."""
        events = [
            ("e1", "alice", "login", 5),
            ("e2", "alice", "login", 5),
        ]
        assert summarize(events, 0, 10) == {"alice": {"login": 2}}

    def test_duplicate_id_with_differing_content_first_occurrence_wins(self):
        """S12 (Edge, FR-004): same ID, different user/minute later on —
        the first well-formed occurrence is authoritative."""
        events = [
            ("e1", "alice", "login", 5),
            ("e1", "mallory", "logout", 8),  # same ID, different content -> ignored
        ]
        assert summarize(events, 0, 10) == {"alice": {"login": 1}}
        assert "mallory" not in summarize(events, 0, 10)

    def test_dedup_is_global_not_per_user_or_kind(self):
        """FR-004: an ID already seen for another user/kind is still skipped."""
        events = [
            ("e1", "alice", "login", 5),
            ("e1", "bob", "logout", 6),  # same ID -> skipped even for bob
        ]
        assert summarize(events, 0, 10) == {"alice": {"login": 1}}

    def test_dedup_scope_is_per_call(self):
        """Contract: dedup applies within one call, not persisted across calls."""
        row = [("e1", "alice", "login", 5)]
        assert summarize(row, 0, 10) == summarize(row, 0, 10) == {
            "alice": {"login": 1}
        }


# ---------------------------------------------------------------------------
# User Story 4 - Ignore malformed entries without aborting (S8, S9)
# ---------------------------------------------------------------------------


class TestUserStory4MalformedTolerance:
    def test_malformed_rows_of_each_kind_skipped(self):
        """S8 / US4-1, US4-3, US4-4 (FR-006): each malformed shape is skipped,
        all well-formed rows still counted, no exception (FR-007)."""
        events = [
            ("e1", "alice", "login", 5),        # well-formed
            ("bad", "alice", "login"),          # wrong arity (3)
            ("bad", "alice", "login", 5, "x"),  # wrong arity (5)
            (None, "alice", "login", 5),        # event_id not a str
            (42, "alice", "login", 5),          # event_id not a str
            ("e2", None, "login", 5),           # user not a str
            ("e3", "alice", None, 5),           # kind not a str
            ("e4", "alice", "login", True),     # bool minute rejected
            ("e5", "alice", "login", "5"),      # minute not an int
            ("e6", "alice", "login", 5.0),      # minute not an int
            ("e7", "bob", "login", 6),          # well-formed
        ]
        assert summarize(events, 0, 10) == {
            "alice": {"login": 1},
            "bob": {"login": 1},
        }

    def test_malformed_entry_changes_no_count(self):
        """SC-003: inserting a malformed entry into a valid batch is a no-op."""
        valid = [("e1", "alice", "login", 5), ("e2", "bob", "logout", 6)]
        polluted = valid + [("bad", "alice", "login")]
        assert summarize(polluted, 0, 10) == summarize(valid, 0, 10)

    def test_all_entries_malformed_returns_empty_summary(self):
        """S9 / US4-2 (FR-008): every row bad -> {} and no error."""
        events = [
            ("bad", "alice", "login"),
            ("bad", "alice", "login", 5, "x"),
            (None, None, None, None),
            ("e1", "alice", "login", "5"),
        ]
        assert summarize(events, 0, 10) == {}

    def test_malformed_row_does_not_claim_its_id(self):
        """Contract + FR-004: a malformed first occurrence never registers its
        ID, so a later well-formed row with that ID is counted."""
        events = [
            ("e1", "alice", "login"),        # malformed, must not claim "e1"
            ("e1", "alice", "login", 5),     # first well-formed -> counted
        ]
        assert summarize(events, 0, 10) == {"alice": {"login": 1}}

    def test_malformed_rows_outside_validation_missing_fields(self):
        """US4-3: entries missing required fields are ignored (None fields)."""
        events = [
            (None, "alice", "login", 5),
            ("e1", None, "login", 5),
            ("e2", "alice", None, 5),
            ("e3", "alice", "login", None),
        ]
        assert summarize(events, 0, 10) == {}

    def test_extra_data_disqualification_not_applied_beyond_arity_rule(self):
        """Spec Edge Case: extra data does not disqualify — but under the fixed
        4-tuple contract arity > 4 is malformed (data-model.md); arity 4 with
        any string/int values that pass the type rules is counted."""
        events = [("e1", "alice", "weird-kind-with-data", 5)]
        assert summarize(events, 0, 10) == {"alice": {"weird-kind-with-data": 1}}
