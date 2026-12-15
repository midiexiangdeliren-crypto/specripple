"""Test-first acceptance tests for the kind-filtering change (specs/001-feature).

Requirement change on top of the established `app.summarize(events, start, end)`:
the target signature is `summarize(events, start, end, *, kinds=None)`
(FR-101). Maps to spec.md US1-US4, FR-101..FR-108, SC-101..SC-104 and the
examples in specs/001-feature/contracts/summarize.md.

Event row: (event_id, user, kind, minute). Window [start, end] inclusive.

These tests are authored BEFORE implementation: cases marked
`requires_new_behavior` exercise the new `kinds` option and are expected to
FAIL against the old production code (which rejects the parameter entirely).
Cases covering `kinds=None` / omitted behavior must keep passing unchanged.
"""

import json

import pytest

from app import summarize


def json_of(summary):
    """Byte-identical comparison form per contracts/summarize.md."""
    return json.dumps(summary, sort_keys=True)


def call(events, start, end, kinds=...):
    """Call summarize; ... (sentinel) means 'omit kinds' entirely."""
    if kinds is ...:
        return summarize(events, start, end)
    return summarize(events, start, end, kinds=kinds)


# ---------------------------------------------------------------------------
# FR-101: signature — kinds exists and is keyword-only
# ---------------------------------------------------------------------------


class TestSignature:
    def test_accepts_kinds_keyword_argument(self):
        """FR-101: `kinds` is accepted as a keyword argument."""
        events = [("e1", "alice", "login", 5)]
        assert call(events, 0, 10, kinds={"login"}) == {"alice": {"login": 1}}

    def test_kinds_is_keyword_only(self):
        """FR-101 / Assumption: kinds must not bind positionally."""
        events = [("e1", "alice", "login", 5)]
        with pytest.raises(TypeError):
            summarize(events, 0, 10, {"login"})


# ---------------------------------------------------------------------------
# US1 (FR-103): non-empty kinds counts only selected kinds
# ---------------------------------------------------------------------------


class TestKindFiltering:
    def test_only_selected_kind_counted(self):
        """US1-1 (SC-102): kinds={'login'} keeps login, drops logout."""
        events = [
            ("e1", "alice", "login", 5),
            ("e2", "alice", "logout", 7),
        ]
        assert call(events, 0, 10, kinds={"login"}) == {"alice": {"login": 1}}

    def test_multiple_selected_kinds_per_user(self):
        """US1-2: counts restricted to each user's selected kinds."""
        events = [
            ("e1", "alice", "login", 1),
            ("e2", "alice", "logout", 2),
            ("e3", "bob", "login", 3),
            ("e4", "bob", "logout", 4),
        ]
        assert call(events, 0, 10, kinds={"login", "logout"}) == {
            "alice": {"login": 1, "logout": 1},
            "bob": {"login": 1, "logout": 1},
        }

    def test_no_event_kind_selected_returns_empty_summary(self):
        """US1-3 / Edge: non-empty kinds matching no event -> {}."""
        events = [("e1", "alice", "logout", 5)]
        assert call(events, 0, 10, kinds={"login"}) == {}

    def test_unselected_kind_user_fully_absent(self):
        """FR-103: a user with only unselected-kind events does not appear."""
        events = [
            ("e1", "alice", "login", 5),
            ("e2", "bob", "logout", 6),
        ]
        summary = call(events, 0, 10, kinds={"login"})
        assert summary == {"alice": {"login": 1}}
        assert "bob" not in summary

    def test_contract_example_logout_filtered(self):
        """contracts/summarize.md example: logout filtered by kinds."""
        events = [("e1", "alice", "login", 5), ("e2", "alice", "logout", 7)]
        assert call(events, 0, 10, kinds={"login"}) == {"alice": {"login": 1}}

    def test_kinds_as_list_same_as_set(self):
        """Edge / assumption: membership testing — list behaves like set."""
        events = [("e1", "alice", "login", 5), ("e2", "alice", "logout", 7)]
        assert call(events, 0, 10, kinds=["login"]) == {"alice": {"login": 1}}

    def test_kinds_as_tuple_same_as_set(self):
        """Edge / assumption: tuple collection is acceptable."""
        events = [("e1", "alice", "login", 5)]
        assert call(events, 0, 10, kinds=("login",)) == {"alice": {"login": 1}}

    def test_kinds_composes_with_window(self):
        """FR-108: both window and kind selection must select an event."""
        events = [
            ("e1", "alice", "login", 5),   # selected kind, in window
            ("e2", "alice", "login", 15),  # selected kind, out of window
            ("e3", "bob", "logout", 6),    # in window, unselected kind
        ]
        assert call(events, 0, 10, kinds={"login"}) == {"alice": {"login": 1}}

    def test_kinds_with_inverted_window_returns_empty(self):
        """FR-108: window semantics unchanged; inverted window -> {}."""
        events = [("e1", "alice", "login", 5)]
        assert call(events, 10, 0, kinds={"login"}) == {}

    def test_malformed_rows_skipped_even_if_kind_matches_selection(self):
        """FR-107: malformed handling precedes kind filtering; unchanged."""
        events = [
            ("e1", "alice", "login"),          # arity 3 -> malformed
            ("e2", "alice", "login", "5"),     # minute not int -> malformed
            ("e3", "alice", "login", 5),       # well-formed, selected kind
        ]
        assert call(events, 0, 10, kinds={"login"}) == {"alice": {"login": 1}}


# ---------------------------------------------------------------------------
# US2 (FR-102): kinds omitted / None preserves established behavior
# ---------------------------------------------------------------------------


class TestKindsOptionalPreservesBehavior:
    def test_omitted_kinds_established_result(self):
        """US2-1 (SC-101): no kinds -> pre-change summary."""
        events = [
            ("e1", "alice", "login", 0),
            ("e2", "alice", "logout", 10),
            ("e3", "bob", "login", 15),
        ]
        assert call(events, 0, 10) == {"alice": {"login": 1, "logout": 1}}

    def test_explicit_none_identical_to_omitted(self):
        """US2-2 (SC-101): kinds=None is identical to omitting the argument."""
        events = [
            ("e1", "alice", "login", 5),
            ("e2", "alice", "logout", 7),
            ("e1", "mallory", "logout", 8),  # duplicate ID
        ]
        assert call(events, 0, 10) == call(events, 0, 10, kinds=None)
        assert call(events, 0, 10) == {"alice": {"login": 1, "logout": 1}}

    def test_none_does_not_change_dedup(self):
        """US2-3 (FR-102): dedup unchanged without kinds — first wins."""
        events = [
            ("e1", "alice", "login", 5),
            ("e1", "alice", "logout", 6),  # same ID -> skipped, any kind
        ]
        assert call(events, 0, 10) == {"alice": {"login": 1}}

    def test_none_does_not_change_window_bounds(self):
        """FR-102/FR-108: inclusive bounds intact when kinds is None."""
        events = [
            ("e1", "alice", "login", 0),
            ("e2", "alice", "login", 10),
            ("e3", "bob", "login", 11),
        ]
        assert call(events, 0, 10, kinds=None) == {"alice": {"login": 2}}

    def test_none_does_not_change_malformed_tolerance(self):
        """FR-102/FR-107: malformed rows skipped as before when kinds is None."""
        events = [
            ("e1", "alice", "login", 5),
            ("bad", "alice", "login"),
            ("e2", "alice", "login", True),  # bool minute rejected
        ]
        assert call(events, 0, 10, kinds=None) == {"alice": {"login": 1}}


# ---------------------------------------------------------------------------
# US3 (FR-104, FR-105): filter happens BEFORE dedup
# ---------------------------------------------------------------------------


class TestFilterBeforeDedup:
    def test_unselected_occurrence_does_not_suppress_selected(self):
        """US3-1 (SC-103, contract example): logout first must not claim e1
        against the later login occurrence when kinds={'login'}."""
        events = [
            ("e1", "alice", "logout", 5),  # unselected kind
            ("e1", "alice", "login", 5),   # selected kind, same ID
        ]
        assert call(events, 0, 10, kinds={"login"}) == {"alice": {"login": 1}}

    def test_selected_first_unselected_second(self):
        """Edge: opposite order — selected occurrence counted, unselected
        occurrence filtered before dedup and has no effect."""
        events = [
            ("e1", "alice", "login", 5),
            ("e1", "alice", "logout", 6),
        ]
        assert call(events, 0, 10, kinds={"login"}) == {"alice": {"login": 1}}

    def test_dedup_still_applies_among_selected_kinds(self):
        """US3-2 (FR-105, contract example): first selected occurrence wins."""
        events = [
            ("e1", "alice", "login", 5),
            ("e1", "alice", "login", 6),
        ]
        assert call(events, 0, 10, kinds={"login"}) == {"alice": {"login": 1}}

    def test_unselected_kind_does_not_claim_id_for_other_user(self):
        """FR-104: unselected-kind occurrence must not claim its ID even for
        another user's later selected-kind occurrence of the same ID."""
        events = [
            ("e1", "mallory", "logout", 5),  # unselected -> must not claim e1
            ("e1", "alice", "login", 6),     # selected -> counted
        ]
        summary = call(events, 0, 10, kinds={"login"})
        assert summary == {"alice": {"login": 1}}
        assert "mallory" not in summary

    def test_id_only_with_unselected_kind_not_counted(self):
        """US3-3: an ID occurring only with an unselected kind never counts."""
        events = [("e3", "alice", "logout", 5)]
        assert call(events, 0, 10, kinds={"login"}) == {}


# ---------------------------------------------------------------------------
# US4 (FR-106): empty kinds selection -> empty summary
# ---------------------------------------------------------------------------


class TestEmptyKinds:
    def test_empty_set_returns_empty_summary(self):
        """US4-1 (SC-104, contract example): kinds=set() -> {}."""
        events = [("e1", "alice", "login", 5)]
        assert call(events, 0, 10, kinds=set()) == {}

    def test_empty_set_raises_no_error_over_valid_batch(self):
        """US4-2 (SC-104): no exception, identical to any nothing-selected."""
        events = [
            ("e1", "alice", "login", 5),
            ("e2", "bob", "logout", 6),
        ]
        assert json_of(call(events, 0, 10, kinds=set())) == json_of({})

    def test_empty_list_and_tuple_equivalent(self):
        """T011: any empty collection selects nothing."""
        events = [("e1", "alice", "login", 5)]
        assert call(events, 0, 10, kinds=[]) == {}
        assert call(events, 0, 10, kinds=()) == {}

    def test_empty_kinds_is_not_unfiltered_behavior(self):
        """FR-106: empty kinds must NOT fall back to counting everything."""
        events = [("e1", "alice", "login", 5)]
        assert call(events, 0, 10, kinds=set()) != call(events, 0, 10)
