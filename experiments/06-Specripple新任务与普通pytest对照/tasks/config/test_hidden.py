import pytest

from app import merge_settings


@pytest.mark.parametrize("defaults,override,expected", [
    ({"a": 1, "b": 2}, {"a": None, "z": None}, {"b": 2}),
    ({"a": {"x": 1, "y": 2}}, {"a": {"x": None}}, {"a": {"y": 2}}),
    ({"a": {"b": {"x": 1}}}, {"a": {"b": {"y": 2}}}, {"a": {"b": {"x": 1, "y": 2}}}),
    ({"a": [1, 2]}, {"a": [None]}, {"a": [None]}),
    ({"a": 7}, {"a": {"x": None}}, {"a": {"x": None}}),
    ({}, {"a": {"x": None}}, {"a": {"x": None}}),
])
def test_overlay(defaults, override, expected):
    assert merge_settings(defaults, override) == expected


def test_result_does_not_alias_inputs():
    defaults = {"left": {"items": [1]}}
    override = {"right": [{"items": [2]}]}
    result = merge_settings(defaults, override)
    result["left"]["items"].append(7)
    result["right"][0]["items"].clear()
    assert defaults == {"left": {"items": [1]}}
    assert override == {"right": [{"items": [2]}]}
