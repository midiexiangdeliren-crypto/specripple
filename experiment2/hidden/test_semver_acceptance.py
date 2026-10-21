"""Hidden independent acceptance tests for case R2 (python-semver).

Behaviour-level only. Run:
    cd <repo> && PYTHONPATH="src;tests" python -m pytest <this file> -q
"""

import pytest

import semver
from semver import Version


def test_s1_zero_major_bumps_patch():
    assert str(Version.parse("0.4.5").bump_minor()) == "0.4.6"


def test_s2_zero_major_small_versions():
    assert str(Version.parse("0.0.7").bump_minor()) == "0.0.8"


def test_s3_zero_major_clears_prerelease_and_build():
    assert str(Version.parse("0.4.5-pre.2+build.4").bump_minor()) == "0.4.6"


def test_s4_nonzero_major_is_unchanged():
    assert str(Version.parse("3.4.5").bump_minor()) == "3.5.0"


def test_s5_nonzero_major_with_prerelease():
    assert str(Version.parse("1.2.3-pre.1").bump_minor()) == "1.3.0"


def test_s6_deprecated_module_function_follows():
    assert semver.bump_minor("0.4.5") == "0.4.6"
    assert semver.bump_minor("2.4.5") == "2.5.0"


def test_s7_bump_patch_is_untouched():
    assert str(Version.parse("0.4.5").bump_patch()) == "0.4.6"
    assert str(Version.parse("3.4.5-pre.1").bump_patch()) == "3.4.6"


def test_s8_next_version_minor_follows_the_new_rule():
    assert str(Version.parse("0.2.5").next_version(part="minor")) == "0.2.6"
    assert str(Version.parse("2.2.5").next_version(part="minor")) == "2.3.0"


def test_s9_other_bumps_are_untouched():
    assert str(Version.parse("0.4.5").bump_major()) == "1.0.0"
    assert str(Version.parse("0.4.5").bump_prerelease()) == "0.4.5-rc.1"


@pytest.mark.parametrize("value", ["0.0.1", "0.4.5", "0.4.5-pre.2+build.4"])
def test_s10_result_object_is_a_version(value):
    result = Version.parse(value).bump_minor()
    assert isinstance(result, Version)
