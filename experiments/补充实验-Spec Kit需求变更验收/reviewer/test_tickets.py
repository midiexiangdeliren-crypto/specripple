from app import list_tickets

ROWS = [("k", 5, 1, "open"), ("f", 5, 7, "open"), ("b", 5, 7, "open"),
        ("w", 7, 0, "closed"), ("a", 5, 8, "closed"), ("z", 1, 15, "open")]


def test_change_newest_priority_then_id():
    assert list_tickets(ROWS, 10, newest_first=True) == (["w", "a", "b", "f", "k", "z"], None)


def test_change_walk_newest_pages():
    ids, cursor = list_tickets(ROWS, 2, newest_first=True)
    assert ids == ["w", "a"] and cursor is not None
    ids, cursor = list_tickets(ROWS, 2, after=cursor, newest_first=True)
    assert ids == ["b", "f"] and cursor is not None
    assert list_tickets(ROWS, 2, after=cursor, newest_first=True) == (["k", "z"], None)


def test_change_filtered_cursor():
    ids, cursor = list_tickets(ROWS, 2, status="open", newest_first=True)
    assert ids == ["b", "f"] and cursor is not None
    assert list_tickets(ROWS, 2, after=cursor, status="open", newest_first=True) == (["k", "z"], None)


def test_change_removed_cursor():
    _, cursor = list_tickets(ROWS, 3, newest_first=True)
    remaining = [row for row in ROWS if row[0] != "b"]
    assert list_tickets(remaining, 9, after=cursor, newest_first=True) == (["f", "k", "z"], None)


def test_change_no_mutation():
    rows = ROWS.copy()
    list_tickets(rows, 2, newest_first=True)
    assert rows == ROWS


def test_regression_default_order():
    assert list_tickets(ROWS, 10) == (["w", "k", "b", "f", "a", "z"], None)


def test_regression_legacy_cursor_encoding():
    import base64
    import json

    cursor = base64.urlsafe_b64encode(json.dumps({"p": -5, "c": 1, "t": "k"}).encode()).decode()
    assert list_tickets(ROWS, 10, after=cursor) == (["b", "f", "a", "z"], None)
