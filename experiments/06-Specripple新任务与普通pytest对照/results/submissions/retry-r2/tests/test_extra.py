import pytest

from app import retry_delay


def test_first_retry_initial():
    assert retry_delay(1, 8, 30) == 8


def test_doubling():
    assert retry_delay(2, 8, 100) == 16
    assert retry_delay(3, 8, 100) == 32
    assert retry_delay(4, 8, 100) == 64


def test_capped_at_maximum():
    assert retry_delay(5, 8, 50) == 50
    assert retry_delay(100, 8, 30) == 30


def test_server_supplied_minimum():
    assert retry_delay(1, 8, 30, 17) == 17


def test_retry_after_then_capped():
    assert retry_delay(1, 8, 30, 50) == 30


def test_zero_initial():
    assert retry_delay(3, 0, 30) == 0


def test_zero_maximum():
    assert retry_delay(1, 8, 0) == 0


def test_invalid_inputs():
    with pytest.raises(ValueError):
        retry_delay(0, 8, 30)
    with pytest.raises(ValueError):
        retry_delay(-1, 8, 30)
    with pytest.raises(ValueError):
        retry_delay(1, -8, 30)
    with pytest.raises(ValueError):
        retry_delay(1, 8, -30)
    with pytest.raises(ValueError):
        retry_delay(1, 8, 30, -5)


def test_huge_attempt_saturates():
    # attempt with a million+ bits: must not construct huge powers
    assert retry_delay(2 ** 20 + 1, 8, 30) == 30
