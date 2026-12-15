from app import merge_settings


def test_legacy_flat_replacement():
    assert merge_settings({"port": 10}, {"port": 11}) == {"port": 11}


def test_legacy_add_key():
    assert merge_settings({"enabled": True}, {"name": "local"}) == {
        "enabled": True, "name": "local",
    }


def test_merge_two_nested_objects():
    assert merge_settings({"a": {"x": 1}}, {"a": {"y": 2}}) == {
        "a": {"x": 1, "y": 2},
    }
