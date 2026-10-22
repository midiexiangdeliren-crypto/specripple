"""Hidden independent acceptance tests for case R1 (python-humanize).

Behaviour-level only; uses the public API that exists upstream.
Run: cd <repo> && PYTHONPATH=src python -m pytest <this file>
"""

import pytest

import humanize


def test_h1_default_precision_is_two_decimals():
    assert humanize.naturalsize(1_000_000) == "1.00 MB"


def test_h2_binary_suffix_precision():
    assert humanize.naturalsize(1_000_000, binary=True) == "976.56 KiB"


def test_h3_gnu_mode_precision():
    assert humanize.naturalsize(1_000_000, gnu=True) == "976.56K"


def test_h4_small_value_precision():
    assert humanize.naturalsize(3000) == "3.00 kB"
    assert humanize.naturalsize(3000, gnu=True) == "2.93K"


def test_h5_byte_suffixes_are_preserved():
    assert humanize.naturalsize(1) == "1 Byte"
    assert humanize.naturalsize(0) == "0 Bytes"
    assert humanize.naturalsize(300) == "300 Bytes"


def test_h6_explicit_format_still_wins():
    assert humanize.naturalsize(1000, format="%.3f") == "1.000 kB"
    assert humanize.naturalsize(3000, False, True, "%.0f") == "3K"


def test_h7_negative_values():
    assert humanize.naturalsize(-1000) == "-1.00 kB"


def test_h8_rounding_carry_is_preserved():
    # 999999 B is 999.999 kB; with two decimals it must still carry to 1.00 MB.
    assert humanize.naturalsize(999999) == "1.00 MB"


def test_h9_string_input_is_still_accepted():
    assert humanize.naturalsize("1000") == "1.00 kB"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (10**9, "1.00 GB"),
        (10**12, "1.00 TB"),
        (1024**2, "1.00 MiB"),
    ],
)
def test_h10_larger_suffixes(value, expected):
    assert humanize.naturalsize(value, binary=value in (1024**2,)) == expected
