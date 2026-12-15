"""Frozen test-coverage tasks and evaluator-only implementations."""

CASES = {
    "shipping": {
        "title": "Shipping quotes",
        "rules": {
            "US1": "Standard orders below 129 yuan cost 8 yuan to ship. At or above 129 yuan they ship free.",
            "US2": "Express orders pay a 12 yuan shipping surcharge in addition to the standard shipping charge.",
            "US3": "An order of 50 yuan with standard shipping still costs 8 yuan to ship.",
        },
        "implementation": """def quote(subtotal, express=False):
    base = 0 if subtotal >= {threshold} else 8
    return base + ({surcharge} if express else 0)
""",
        "old": {"threshold": 99, "surcharge": 0},
        "new": {"threshold": 129, "surcharge": 12},
        "revert": {"US1": "threshold", "US2": "surcharge"},
        "public": """from app import quote


def test_small_standard_order():
    assert quote(50) == 8


def test_large_standard_order():
    assert quote(200) == 0
""",
        "oracle": """from app import quote


def test_US1():
    assert quote(100) == 8
    assert quote(129) == 0


def test_US2():
    assert quote(200, express=True) == 12
    assert quote(50, express=True) == 20
""",
    },
    "credits": {
        "title": "Class credit redemption",
        "rules": {
            "US1": "A group class costs 3 credits per seat, including a booking for one person.",
            "US2": "An evening group class adds a single 2-credit fee per booking, even when multiple seats are booked.",
            "US3": "A daytime private class still costs 8 credits per seat. A daytime booking for two seats costs 16 credits.",
        },
        "implementation": """def credits(kind, seats=1, evening=False):
    rate = 8 if kind == "private" else {group}
    return rate * seats + ({fee} if evening and kind == "group" else 0)
""",
        "old": {"group": 2, "fee": 0},
        "new": {"group": 3, "fee": 2},
        "revert": {"US1": "group", "US2": "fee"},
        "public": """from app import credits


def test_two_private_seats():
    assert credits("private", seats=2) == 16
""",
        "oracle": """from app import credits


def test_US1():
    assert credits("group") == 3
    assert credits("group", seats=3) == 9


def test_US2():
    assert credits("group", seats=3, evening=True) - credits("group", seats=3) == 2
""",
    },
}
