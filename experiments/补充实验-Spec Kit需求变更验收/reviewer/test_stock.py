import pytest

from app import reserve_batch


def test_change_equal_floor_allowed():
    assert reserve_batch({"a": 9}, [("x", "a", 6)], minimum_stock={"a": 3})[0] == {"a": 3}


def test_change_floor_refuses_without_reserving():
    assert reserve_batch({"b": 10}, [("y", "b", 8)], minimum_stock={"b": 3}) == (
        {"b": 10}, {}, [("y", "insufficient_stock")],
    )


def test_change_floor_is_per_sku_and_ordered():
    result = reserve_batch({"c": 5, "d": 8}, [("z", "c", 3), ("w", "c", 1), ("v", "d", 8)],
                           minimum_stock={"c": 2})
    assert result == ({"c": 2, "d": 0}, {"z": ("c", 3), "v": ("d", 8)},
                      [("z", "reserved"), ("w", "insufficient_stock"), ("v", "reserved")])


@pytest.mark.parametrize("floor", [-1, 2.5, True])
def test_change_rejects_invalid_floor(floor):
    with pytest.raises(ValueError):
        reserve_batch({"e": 7}, [], minimum_stock={"e": floor})


def test_regression_retry_reserves_once():
    assert reserve_batch({"f": 409}, [("p", "f", 2), ("p", "f", 2)]) == (
        {"f": 407}, {"p": ("f", 2)}, [("p", "reserved"), ("p", "already_handled")],
    )


def test_regression_no_mutation():
    stock, existing = {"g": 12}, {"old": ("g", 3)}
    result = reserve_batch(stock, [("new", "g", 2)], existing)
    result[0].clear()
    result[1].clear()
    assert stock == {"g": 12}
    assert existing == {"old": ("g", 3)}
