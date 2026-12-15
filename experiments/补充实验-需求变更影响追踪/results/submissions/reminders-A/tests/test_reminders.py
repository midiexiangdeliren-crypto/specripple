from service.reminders import send_at


def test_default():
    assert send_at(200) == 152


def test_explicit():
    assert send_at(200, 8) == 192
