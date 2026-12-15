from engine.expiration import expires_on


def test_automatic():
    assert expires_on(100) == 114


def test_manual():
    assert expires_on(100, False) is None
