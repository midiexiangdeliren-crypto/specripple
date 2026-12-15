from app import summarize


def test_change_selects_types():
    rows = [("1", "u", "x", 1), ("2", "u", "y", 2), ("3", "u", "z", 3)]
    assert summarize(rows, 0, 3, kinds={"x", "z"}) == {"u": {"x": 1, "z": 1}}


def test_change_filter_precedes_dedup():
    rows = [("1", "a", "skip", 1), ("1", "b", "yes", 2), ("1", "c", "yes", 3)]
    assert summarize(rows, 0, 5, kinds={"yes"}) == {"b": {"yes": 1}}


def test_change_empty_set_counts_nothing():
    assert summarize([("1", "u", "x", 3)], 0, 7, kinds=set()) == {}


def test_change_selected_outside_event_does_not_claim_id():
    rows = [("1", "a", "yes", 9), ("1", "b", "yes", 2)]
    assert summarize(rows, 0, 5, kinds={"yes"}) == {"b": {"yes": 1}}


def test_change_none_same_as_omitted():
    rows = [("1", "a", "yes", 9), ("1", "b", "yes", 2)]
    assert summarize(rows, 1, 3, kinds=None) == summarize(rows, 1, 3)


def test_regression_inclusive_bounds():
    rows = [("1", "a", "x", 1), ("2", "a", "x", 3)]
    assert summarize(rows, 1, 3) == {"a": {"x": 2}}


def test_regression_first_well_formed_id_wins():
    rows = [None, ("1", "a", "x", 4), ("1", "b", "x", 3)]
    assert summarize(rows, 0, 7) == {"a": {"x": 1}}
