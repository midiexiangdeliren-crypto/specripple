import pytest

from app import list_tickets

TICKETS = [("b", 5, 2, "open"), ("q", 9, 9, "closed"), ("a", 5, 2, "open"),
           ("c", 5, 1, "open"), ("d", 3, 3, "closed")]


def test_priority_age_and_tie_order():
    assert list_tickets(TICKETS, 100) == (["q", "c", "a", "b", "d"], None)


def test_walk_multiple_pages():
    assert list_tickets(TICKETS, 2) == (["q", "c"], "c")
    assert list_tickets(TICKETS, 2, after="c") == (["a", "b"], "b")
    assert list_tickets(TICKETS, 2, after="b") == (["d"], None)


def test_filter_before_pagination():
    assert list_tickets(TICKETS, 2, status="open") == (["c", "a"], "a")
    assert list_tickets(TICKETS, 2, after="a", status="open") == (["b"], None)


def test_cursor_outside_filter_is_invalid():
    with pytest.raises(ValueError):
        list_tickets(TICKETS, 2, after="q", status="open")


def test_unknown_cursor_is_invalid():
    with pytest.raises(ValueError):
        list_tickets(TICKETS, 2, after="missing")


def test_non_positive_limit_is_invalid():
    with pytest.raises(ValueError):
        list_tickets(TICKETS, 0)


def test_input_order_is_unchanged():
    tickets = TICKETS.copy()
    list_tickets(tickets, 2)
    assert tickets == TICKETS
