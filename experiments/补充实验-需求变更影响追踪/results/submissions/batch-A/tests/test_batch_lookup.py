import pytest

from worker.batch_lookup import validate_lookup


def test_allowed():
    assert validate_lookup(list(range(75))) == 75


def test_rejected():
    with pytest.raises(ValueError):
        validate_lookup(list(range(76)))
