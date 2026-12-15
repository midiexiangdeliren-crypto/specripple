from app import reserve_batch


def test_sequential_partial_success():
    assert reserve_batch({"a": 5}, [("x", "a", 4), ("y", "a", 2)]) == (
        {"a": 1}, {"x": ("a", 4)}, [("x", "accepted"), ("y", "insufficient")],
    )


def test_retry_in_one_batch():
    remaining, reservations, outcomes = reserve_batch({"a": 5}, [("x", "a", 2)] * 2)
    assert (remaining, reservations, outcomes) == (
        {"a": 3}, {"x": ("a", 2)}, [("x", "accepted"), ("x", "duplicate")],
    )


def test_existing_conflict():
    assert reserve_batch({"a": 5, "b": 4}, [("x", "b", 1)], {"x": ("a", 2)}) == (
        {"a": 5, "b": 4}, {"x": ("a", 2)}, [("x", "conflict")],
    )


def test_existing_retry_does_not_charge():
    assert reserve_batch({"a": 5}, [("x", "a", 2)], {"x": ("a", 2)}) == (
        {"a": 5}, {"x": ("a", 2)}, [("x", "duplicate")],
    )


def test_invalid_rows_do_not_record_ids():
    assert reserve_batch({"a": 1}, [("x", "missing", 1), ("x", "a", 0), ("x", "a", 1)]) == (
        {"a": 0}, {"x": ("a", 1)}, [("x", "invalid"), ("x", "invalid"), ("x", "accepted")],
    )


def test_failed_request_can_retry():
    assert reserve_batch({"a": 3}, [("x", "a", 9), ("x", "a", 2)])[2] == [
        ("x", "insufficient"), ("x", "accepted"),
    ]


def test_no_input_aliases():
    stock, requests, existing = {"a": 3}, [("new", "a", 2)], {"old": ("a", 1)}
    remaining, reservations, _ = reserve_batch(stock, requests, existing)
    remaining.clear()
    reservations.clear()
    assert (stock, requests, existing) == (
        {"a": 3}, [("new", "a", 2)], {"old": ("a", 1)},
    )
