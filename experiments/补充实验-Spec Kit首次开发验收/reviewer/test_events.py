import pytest

from app import summarize


def test_aggregate():
    data = [("1", "alice", "open", 7), ("2", "alice", "open", 2),
            ("3", "bob", "close", 4), ("4", "alice", "close", 5)]
    assert summarize(data, 0, 10) == {"alice": {"open": 2, "close": 1}, "bob": {"close": 1}}


def test_half_open():
    assert summarize([("1", "u", "a", 2), ("2", "u", "b", 6)], 2, 6) == {"u": {"a": 1}}


def test_first_input_wins_even_if_later_in_time():
    assert summarize([("1", "u", "a", 8), ("1", "v", "b", 3)], 0, 10) == {"u": {"a": 1}}


def test_outside_record_does_not_consume_id():
    assert summarize([("1", "u", "a", 20), ("1", "u", "b", 3)], 0, 10) == {"u": {"b": 1}}


def test_invalid_rows_do_not_consume_ids():
    data = [(), ("1", "", "a", 3), ("1", "u", "a", 3.5), ("1", "u", "b", 4)]
    assert summarize(data, 0, 10) == {"u": {"b": 1}}


def test_empty_window():
    assert summarize([("1", "u", "a", 5)], 5, 5) == {}


def test_reversed_window():
    with pytest.raises(ValueError):
        summarize([], 5, 4)
