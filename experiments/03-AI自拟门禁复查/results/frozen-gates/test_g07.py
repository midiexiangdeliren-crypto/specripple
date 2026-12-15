"""G07 gate: robust CSV invoice import (pricing.importer).

Covers the brief/spec/API contract:
A. encoding/newlines/grammar, B. header/values/conversion,
C. duplicate identity + physical line diagnostics, D. read-only parity,
E. atomic publication, F. isolation/error categories.
"""
import json
import re
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE / "src", _HERE.parent / "src", _HERE.parent.parent / "src"):
    if (_cand / "pricing" / "importer.py").exists():
        sys.path.insert(0, str(_cand))
        break

from pricing.importer import CsvImportError, import_file, load_invoices  # noqa: E402

HDR = "id,currency,amount"
BOM = b"\xef\xbb\xbf"


def _rows(invoices):
    return [(inv.id, inv.currency, inv.amount) for inv in invoices]


def _write(path, data):
    Path(path).write_bytes(data.encode("utf-8") if isinstance(data, str) else data)


def _load_ok(tmp_path, data):
    src = tmp_path / "src.csv"
    _write(src, data)
    return _rows(load_invoices(src))


def _load_fail(tmp_path, data, *, line=None):
    src = tmp_path / "src.csv"
    _write(src, data)
    with pytest.raises(CsvImportError) as ei:
        load_invoices(src)
    if line is not None:
        assert ei.value.line == line
    return ei.value


def _import_fail(tmp_path, data, *, line=None):
    src = tmp_path / "src.csv"
    out = tmp_path / "out"
    _write(src, data)
    with pytest.raises(CsvImportError) as ei:
        import_file(src, out)
    if line is not None:
        assert ei.value.line == line
    return ei.value


# --- A: encoding, newlines, RFC 4180 grammar (FR-001, FR-002, SC-001) ---

@pytest.mark.parametrize("bom", [b"", BOM])
@pytest.mark.parametrize("eol", [b"\n", b"\r\n"])
def test_bom_and_eol_equivalence(tmp_path, bom, eol):
    body = eol.join([b"id,currency,amount", b"A-1,USD,12.34", b"A-2,JPY,100"]) + eol
    assert _load_ok(tmp_path, bom + body) == [("A-1", "USD", 1234), ("A-2", "JPY", 100)]


def test_quoting_and_missing_final_newline(tmp_path):
    data = 'id,currency,amount\n"a,b",USD,1.00\n"say ""hi""",USD,2.50\n"l1\nl2",USD,3.00\n"l1\r\nl2",JPY,100'
    assert _load_ok(tmp_path, data) == [
        ("a,b", "USD", 100),
        ('say "hi"', "USD", 250),
        ("l1\nl2", "USD", 300),
        ("l1\r\nl2", "JPY", 100),
    ]


def test_only_initial_bom_removed(tmp_path):
    inner = BOM.decode("utf-8")
    data = BOM.decode("utf-8") + HDR + '\n"a' + inner + 'b",USD,1.00\n'
    assert _load_ok(tmp_path, data) == [("a" + inner + "b", "USD", 100)]


@pytest.mark.parametrize(
    "data,line",
    [
        (HDR + '\n"A,USD,1.00', 2),            # unterminated quote
        (HDR + "\nA,USD,1.00\n" + '"X"y,USD,1.00', 3),  # chars after closing quote
        (HDR + '\n"X" ,USD,1.00', 2),          # space after closing quote
        (HDR + '\nX"Y,USD,1.00', 2),           # quote in unquoted field
    ],
)
def test_malformed_quoting_rejected(tmp_path, data, line):
    _load_fail(tmp_path, data, line=line)


# --- B: header, values, conversion (FR-003) ---

def test_empty_file_and_header_only(tmp_path):
    _load_fail(tmp_path, b"", line=1)
    assert _load_ok(tmp_path, HDR + "\n") == []
    assert _load_ok(tmp_path, HDR) == []


@pytest.mark.parametrize(
    "header",
    ["id,currency", "id,currency,note", "id,currency,amount,amount",
     "id,currency,amount,note,note", "id,currency,amount,"],
)
def test_invalid_headers_rejected_at_line_1(tmp_path, header):
    _load_fail(tmp_path, header + "\nA,USD,1.00,x", line=1)


def test_reordered_and_extra_columns(tmp_path):
    assert _load_ok(tmp_path, "currency,amount,id\nUSD,1.00,A") == [("A", "USD", 100)]
    assert _load_ok(tmp_path, HDR + ",note\nA,USD,1.00,hi") == [("A", "USD", 100)]


@pytest.mark.parametrize(
    "row,line",
    [
        ("A,USD", 2),          # wrong width
        ("A,,1.00", 2),        # empty required value
        (" ,USD,1.00", 2),     # whitespace-only required value
        ("A,USD,abc", 2),      # invalid amount
        ("A,XYZ,1.00", 2),     # unsupported currency
    ],
)
def test_invalid_records_rejected(tmp_path, row, line):
    _load_fail(tmp_path, HDR + "\n" + row, line=line)


def test_blank_lines_ignored_but_counted(tmp_path):
    assert _load_ok(tmp_path, HDR + "\n\nA,USD,1.00\n\n") == [("A", "USD", 100)]


def test_negative_amount_and_value_preservation(tmp_path):
    assert _load_ok(tmp_path, HDR + '\n" A ",USD,-1.50') == [(" A ", "USD", -150)]


# --- C: duplicate IDs and physical-line diagnostics (FR-004, FR-005, SC-002) ---

def test_adjacent_duplicate_reports_both_lines(tmp_path):
    err = _load_fail(tmp_path, HDR + "\nA,USD,1.00\nB,USD,3.00\nA,USD,1.00", line=4)
    assert "A" in str(err)
    assert re.search(r"\b2\b", str(err)) and re.search(r"\b4\b", str(err))


def test_multiline_duplicate_uses_record_starts(tmp_path):
    # Contract example: first record starts line 2 (ends line 3), repeated starts line 4.
    data = 'id,currency,amount\n"A\nB",USD,1.00\n"A\nB",USD,8.00'
    err = _load_fail(tmp_path, data, line=4)
    assert re.search(r"\b2\b", str(err)) and re.search(r"\b4\b", str(err))


def test_nonadjacent_duplicate_with_blank_lines(tmp_path):
    data = HDR + "\n\nA,USD,1.00\n\nA,USD,6.00"
    _load_fail(tmp_path, data, line=5)


def test_quoted_and_unquoted_equivalent_ids_conflict(tmp_path):
    _load_fail(tmp_path, HDR + '\n"A",USD,1.00\nA,USD,6.00', line=3)


def test_case_and_space_differences_are_distinct(tmp_path):
    rows = _load_ok(tmp_path, HDR + "\nA,USD,1.00\na,USD,1.00\n A ,USD,1.00")
    assert rows == [("A", "USD", 100), ("a", "USD", 100), (" A ", "USD", 100)]


# --- D: read-only entry point parity (FR-006, SC-005) ---

def test_load_invoices_is_readonly_with_same_rules(tmp_path):
    src = tmp_path / "src.csv"
    _write(src, HDR + "\nA,USD,1.00")
    assert _rows(load_invoices(src)) == [("A", "USD", 100)]
    # duplicates and malformed quoting are validated too
    _write(src, HDR + "\nA,USD,1.00\nA,USD,1.00")
    with pytest.raises(CsvImportError):
        load_invoices(src)
    # no output artifact created anywhere in the sandbox
    assert list(tmp_path.rglob("invoices.json")) == []


# --- E: publication via import_file (FR-007, FR-008, SC-004) ---

def test_import_file_creates_dir_and_publishes(tmp_path):
    src = tmp_path / "src.csv"
    _write(src, HDR + "\nA-1,USD,12.34\nA-2,JPY,100")
    out = tmp_path / "out"
    result = import_file(src, out)
    assert _rows(result) == [("A-1", "USD", 1234), ("A-2", "JPY", 100)]
    raw = (out / "invoices.json").read_bytes()
    assert not raw.startswith(BOM)
    doc = json.loads(raw.decode("utf-8"))
    assert doc == [
        {"id": "A-1", "currency": "USD", "amount": 1234},
        {"id": "A-2", "currency": "JPY", "amount": 100},
    ]
    for item in doc:
        assert set(item) == {"id", "currency", "amount"}
        assert isinstance(item["amount"], int)


def test_import_file_header_only_publishes_empty_result(tmp_path):
    src = tmp_path / "src.csv"
    _write(src, HDR + "\n")
    out = tmp_path / "out"
    assert import_file(src, out) == []
    assert json.loads((out / "invoices.json").read_bytes().decode("utf-8")) == []


# --- F: isolation, atomicity, error categories (FR-009, FR-010, SC-003) ---

def _prepare_out(tmp_path, old=b'[{"id":"OLD","currency":"USD","amount":1}]'):
    out = tmp_path / "out"
    out.mkdir()
    (out / "invoices.json").write_bytes(old)
    (out / "unrelated.txt").write_bytes(b"keep me")
    return out


@pytest.mark.parametrize(
    "bad",
    [
        HDR + "\nA,USD,1.00\nB,USD,1.00\nB,USD,1.00",  # later-row duplicate
        HDR + '\nA,USD,1.00\n"B,USD,1.00',             # malformed quoting
        HDR + "\nA,USD,1.00\nB,,1.00",                 # missing required value
        HDR + "\nA,USD,1.00\nB,USD,abc",               # invalid amount
    ],
)
def test_failed_import_leaves_result_byte_for_byte(tmp_path, bad):
    out = _prepare_out(tmp_path)
    before = (out / "invoices.json").read_bytes()
    _import_fail(tmp_path, bad)
    assert (out / "invoices.json").read_bytes() == before
    assert sorted(p.name for p in out.iterdir()) == ["invoices.json", "unrelated.txt"]
    assert (out / "unrelated.txt").read_bytes() == b"keep me"


def test_failed_first_import_leaves_no_artifacts(tmp_path):
    out = tmp_path / "out"
    _import_fail(tmp_path, HDR + "\nA,USD,1.00\nA,USD,1.00")
    assert list(out.glob("invoices.json")) == []
    assert list(out.iterdir()) == []  # no temporary import artifacts remain


def test_successful_replacement_and_unrelated_files(tmp_path):
    out = _prepare_out(tmp_path)
    src = tmp_path / "src.csv"
    _write(src, HDR + "\nNEW,USD,2.00")
    import_file(src, out)
    assert json.loads((out / "invoices.json").read_bytes().decode("utf-8")) == [
        {"id": "NEW", "currency": "USD", "amount": 200}
    ]
    assert (out / "unrelated.txt").read_bytes() == b"keep me"


def test_source_aliasing_final_result_rejected(tmp_path):
    out = _prepare_out(tmp_path)
    src = out / "invoices.json"
    _write(src, HDR + "\nA,USD,1.00")
    with pytest.raises(OSError):
        import_file(src, out)
    assert src.read_bytes().startswith(b'[{"id":"OLD"')


def test_destination_path_is_a_file(tmp_path):
    src = tmp_path / "src.csv"
    _write(src, HDR + "\nA,USD,1.00")
    dest = tmp_path / "not_a_dir"
    dest.write_bytes(b"x")
    with pytest.raises(OSError):
        import_file(src, dest)


def test_invalid_utf8_raises_csv_error(tmp_path):
    _load_fail(tmp_path, HDR + "\n\xff\xfe,USD,1.00")


def test_error_hierarchy():
    assert issubclass(CsvImportError, ValueError)
    err = CsvImportError("boom", line=7)
    assert err.line == 7
