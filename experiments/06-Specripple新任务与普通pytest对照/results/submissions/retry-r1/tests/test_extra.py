from app import retry_delay

import pytest


def test_doubling_then_cap():
    assert retry_delay(1, 8, 100) == 8
    assert retry_delay(2, 8, 100) == 16
    assert retry_delay(3, 8, 100) == 32
    assert retry_delay(4, 8, 100) == 64
    assert retry_delay(5, 8, 100) == 100


def test_retry_after_is_minimum_then_capped():
    assert retry_delay(1, 8, 30, 17) == 17
    assert retry_delay(1, 8, 30, 5) == 8
    assert retry_delay(1, 8, 30, 99) == 30
    assert retry_delay(3, 8, 100, 50) == 50
    assert retry_delay(5, 8, 100, 50) == 50


def test_zero_initial():
    assert retry_delay(1, 0, 100) == 0
    assert retry_delay(1, 0, 100, 7) == 7
    assert retry_delay(1, 0, 0, 7) == 0


def test_zero_maximum():
    assert retry_delay(1, 8, 0) == 0
    assert retry_delay(1, 8, 0, 5) == 0


def test_invalid_inputs():
    for args in [(0, 8, 30), (-1, 8, 30), (1, -1, 30), (1, 8, -1), (1, 8, 30, -1)]:
        with pytest.raises(ValueError):
            retry_delay(*args)


def test_huge_attempt_saturates():
    assert retry_delay(2**1_000_000, 8, 100) == 100
    assert retry_delay(2**1_000_000, 8, 100, 3) == 100


def test_huge_retry_after():
    assert retry_delay(1, 8, 100, 10**1_000_000) == 100
