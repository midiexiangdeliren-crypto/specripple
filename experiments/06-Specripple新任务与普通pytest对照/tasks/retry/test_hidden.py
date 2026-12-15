import pytest

from app import retry_delay


@pytest.mark.parametrize("attempt,initial,maximum,header,expected", [
    (4, 3, 80, None, 24),
    (4, 3, 80, 7, 24),
    (4, 3, 80, 93, 80),
    (3, 0, 10, 4, 4),
    (3, 2, 0, 4, 0),
    pytest.param(1 << 1_000_000, 2, 31, None, 31, id="million-bit-attempt"),
])
def test_schedule(attempt, initial, maximum, header, expected):
    assert retry_delay(attempt, initial, maximum, header) == expected


@pytest.mark.parametrize("args", [(0, 3, 10), (1, -3, 10), (1, 3, -10), (1, 3, 10, -1)])
def test_invalid(args):
    with pytest.raises(ValueError):
        retry_delay(*args)
