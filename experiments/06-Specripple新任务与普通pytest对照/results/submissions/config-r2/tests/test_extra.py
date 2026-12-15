import copy

from app import merge_settings


def test_none_at_top_level_deletes_key():
    assert merge_settings({"a": 1, "b": 2}, {"a": None}) == {"b": 2}


def test_none_in_nested_merge_deletes_key():
    assert merge_settings({"a": {"x": 1, "y": 2}}, {"a": {"x": None}}) == {
        "a": {"y": 2},
    }


def test_literal_override_dict_keeps_none_as_data():
    assert merge_settings({"a": 1}, {"a": {"b": None}}) == {"a": {"b": None}}


def test_literal_override_dict_taken_literally():
    assert merge_settings({"a": 1}, {"a": {"b": 2}}) == {"a": {"b": 2}}


def test_list_replaces_whole_value():
    assert merge_settings({"a": {"x": [1, 2]}}, {"a": {"x": [3]}}) == {
        "a": {"x": [3]},
    }


def test_none_inside_replacement_list_is_data():
    assert merge_settings({"a": [1, 2]}, {"a": [None]}) == {"a": [None]}


def test_add_new_nested_key():
    assert merge_settings({"a": {"x": 1}}, {"a": {"y": {"z": 2}}}) == {
        "a": {"x": 1, "y": {"z": 2}},
    }


def test_override_adds_new_top_level_key():
    assert merge_settings({}, {"a": {"b": 1}}) == {"a": {"b": 1}}


def test_inputs_not_mutated():
    defaults = {"a": {"x": 1, "y": [1, 2]}, "b": 3}
    override = {"a": {"y": None, "z": [4]}, "c": {"d": None}}
    d_copy = copy.deepcopy(defaults)
    o_copy = copy.deepcopy(override)
    result = merge_settings(defaults, override)
    assert defaults == d_copy
    assert override == o_copy
    # Output mutable objects are independent of the inputs.
    result["a"]["z"].append(99)
    assert override["a"]["z"] == [4]
    assert defaults == d_copy


def test_output_independent_of_inputs():
    defaults = {"a": {"x": [1]}}
    override = {}
    result = merge_settings(defaults, override)
    result["a"]["x"].append(2)
    assert defaults["a"]["x"] == [1]
