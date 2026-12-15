from app import merge_settings


def test_none_deletes_key_in_nested_merge():
    assert merge_settings({"a": {"x": 1, "y": 2}}, {"a": {"x": None}}) == {"a": {"y": 2}}


def test_none_deletes_key_at_top_level():
    assert merge_settings({"a": 1, "b": 2}, {"a": None}) == {"b": 2}


def test_none_delete_only_during_dict_merge():
    # default has no dict under "a" -> override dict taken literally
    assert merge_settings({"a": 1}, {"a": {"x": None, "y": 2}}) == {"a": {"x": None, "y": 2}}


def test_none_in_literal_dict_stays_data():
    assert merge_settings({}, {"a": {"x": None}}) == {"a": {"x": None}}


def test_none_in_replacement_list_stays_data():
    assert merge_settings({"a": [1]}, {"a": [None, 2]}) == {"a": [None, 2]}


def test_list_replaces_whole_value():
    assert merge_settings({"a": {"b": [1, 2]}}, {"a": {"b": [3]}}) == {"a": {"b": [3]}}


def test_scalar_replaces_dict():
    assert merge_settings({"a": {"x": 1}}, {"a": 5}) == {"a": 5}


def test_dict_replaces_scalar():
    assert merge_settings({"a": 1}, {"a": {"x": 1}}) == {"a": {"x": 1}}


def test_no_mutation_of_inputs():
    d = {"a": {"x": [1, 2]}, "b": {"y": 1}}
    o = {"a": {"x": [3]}, "b": None}
    merge_settings(d, o)
    assert d == {"a": {"x": [1, 2]}, "b": {"y": 1}}
    assert o == {"a": {"x": [3]}, "b": None}


def test_output_independent_of_inputs():
    d = {"a": {"x": [1]}}
    o = {"b": {"z": {"k": 2}}}
    out = merge_settings(d, o)
    out["a"]["x"].append(99)
    out["b"]["z"]["k"] = 99
    assert d == {"a": {"x": [1]}}
    assert o == {"b": {"z": {"k": 2}}}


def test_deeper_recursion():
    assert merge_settings(
        {"a": {"b": {"c": 1, "d": 2}}},
        {"a": {"b": {"d": 3, "e": 4}}},
    ) == {"a": {"b": {"c": 1, "d": 3, "e": 4}}}
