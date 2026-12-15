from app import retry_delay


def test_legacy_first_retry():
    assert retry_delay(1, 8, 30) == 8


def test_legacy_maximum():
    assert retry_delay(2, 8, 10) == 10


def test_server_supplied_minimum():
    assert retry_delay(1, 8, 30, 17) == 17
