"""G08 gate: robust CSV invoice import (pricing.importer).

Covers BOM/CRLF handling, RFC 4180 quoting, duplicate-id diagnostics with
physical line numbers, atomic publication via import_file, and failure paths.
Evidence: G08.md brief, AI specification, and public API contract.
"""

import builtins
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

# Make the public pricing module importable from the usual repo layouts.
_HERE = Path(__file__).resolve().parent
for _cand in (_HERE / "src", _HERE.parent / "src", _HERE.parent.parent / "src"):
    sys.path.insert(0, str(_cand))

from pricing.importer import CsvImportError, import_file, load_invoices

HEADER = "id,currency,amount\n"
BODY = "A-1,USD,12.34\nA-2,JPY,100"
EXPECTED = [
    {"id": "A-1", "currency": "USD", "amount": 1234},
    {"id": "A-2", "currency": "JPY", "amount": 100},
]


def as_dicts(invoices):
    out = []
    for inv in invoices:
        if isinstance(inv, dict):
            out.append({"id": inv["id"], "currency": inv["currency"], "amount": inv["amount"]})
        else:
            out.append({"id": inv.id, "currency": inv.currency, "amount": inv.amount})
    return out


def write_csv(tmp_path, text, name="in.csv", bom=False):
    data = text.encode("utf-8")
    if bom:
        data = b"\xef\xbb\xbf" + data
    p = tmp_path / name
    p.write_bytes(data)
    return p


def result_of(entry, tmp_path, path):
    """Run one entry point and return the semantic invoice list."""
    if entry == "load":
        return as_dicts(load_invoices(path))
    out = tmp_path / "out"
    returned = import_file(path, out)
    assert returned == out / "invoices.json"
    parsed = json.loads(returned.read_text(encoding="utf-8"))
    assert isinstance(parsed, list)  # bare array, no wrapper
    return parsed


def call_entry(entry, tmp_path, path):
    if entry == "load":
        load_invoices(path)
    else:
        import_file(path, tmp_path / "out")


def expect_error(entry, tmp_path, path, line=None):
    with pytest.raises(CsvImportError) as exc:
        call_entry(entry, tmp_path, path)
    if line is not None:
        assert exc.value.line == line
    return exc.value


@pytest.fixture(params=["load", "file"], ids=["load_invoices", "import_file"])
def entry(request):
    return request.param


# ---------------------------------------------------------------- diagnostics

def test_error_is_valueerror():
    assert issubclass(CsvImportError, ValueError)


# --------------------------------------------------- US1: reliable plain import

def test_bom_crlf_combinations_identical(tmp_path, entry):
    text = HEADER + BODY + "\n"
    results = []
    for i, (bom, eol) in enumerate([(False, "\n"), (True, "\n"), (False, "\r\n"), (True, "\r\n")]):
        p = write_csv(tmp_path, text.replace("\n", eol), name=f"in{i}.csv", bom=bom)
        results.append(result_of(entry, tmp_path, p))
    assert results[0] == EXPECTED
    assert all(r == results[0] for r in results[1:])


@pytest.mark.parametrize(
    "raw_id,decoded",
    [
        ('"X,1"', "X,1"),
        ('"He said ""hi"""', 'He said "hi"'),
        ('"L1\nL2"', "L1\nL2"),
        ('"L1\r\nL2"', "L1\r\nL2"),
    ],
)
def test_quoted_ids_preserved(tmp_path, entry, raw_id, decoded):
    p = write_csv(tmp_path, HEADER + raw_id + ",USD,12.34\n")
    assert result_of(entry, tmp_path, p) == [
        {"id": decoded, "currency": "USD", "amount": 1234}
    ]


def test_header_only_yields_empty(tmp_path, entry):
    p = write_csv(tmp_path, HEADER)
    assert result_of(entry, tmp_path, p) == []


def test_final_record_without_newline(tmp_path, entry):
    p = write_csv(tmp_path, HEADER + BODY)
    assert result_of(entry, tmp_path, p) == EXPECTED


def test_bom_inside_field_is_content(tmp_path, entry):
    p = write_csv(tmp_path, HEADER + '"X\ufeffY",USD,1\n')
    assert result_of(entry, tmp_path, p) == [
        {"id": "X\ufeffY", "currency": "USD", "amount": 100}
    ]


def test_amount_and_currency_semantics(tmp_path, entry):
    p = write_csv(tmp_path, HEADER + "A-1,USD, 12.34 \nA-2,JPY,250\nA-3,USD,0.05\n")
    assert result_of(entry, tmp_path, p) == [
        {"id": "A-1", "currency": "USD", "amount": 1234},
        {"id": "A-2", "currency": "JPY", "amount": 250},
        {"id": "A-3", "currency": "USD", "amount": 5},
    ]


def test_header_order_and_extra_columns(tmp_path, entry):
    p = write_csv(tmp_path, "currency,amount,id,note\nUSD,12.34,A-1,hello\nJPY,5,A-2,x\n")
    assert result_of(entry, tmp_path, p) == [
        {"id": "A-1", "currency": "USD", "amount": 1234},
        {"id": "A-2", "currency": "JPY", "amount": 5},
    ]


def test_blank_lines_skipped_including_before_header(tmp_path, entry):
    p = write_csv(tmp_path, "\n\n" + HEADER + "A-1,USD,1\n\nA-2,JPY,7\n\n")
    assert result_of(entry, tmp_path, p) == [
        {"id": "A-1", "currency": "USD", "amount": 100},
        {"id": "A-2", "currency": "JPY", "amount": 7},
    ]


def test_blank_lines_counted_in_physical_lines(tmp_path, entry):
    # header=1, record=2, blanks=3,4, bad record starts on line 5
    p = write_csv(tmp_path, HEADER + "A-1,USD,1\n\n\nA-2,USD,abc\n")
    expect_error(entry, tmp_path, p, line=5)


def test_load_invoices_writes_nothing(tmp_path):
    p = write_csv(tmp_path, HEADER + BODY + "\n")
    load_invoices(p)
    assert list(tmp_path.iterdir()) == [p]


# --------------------------------------------- US2: duplicate identification

def test_duplicate_basic_lines_2_and_4(tmp_path, entry):
    p = write_csv(tmp_path, HEADER + "A-1,USD,1\nA-2,USD,2\nA-1,USD,3\n")
    err = expect_error(entry, tmp_path, p, line=4)
    msg = str(err)
    assert "A-1" in msg and "2" in msg and "4" in msg


def test_duplicate_after_multiline_record_lines_2_and_5(tmp_path, entry):
    p = write_csv(tmp_path, HEADER + '"A-1\n",USD,1\nA-2,USD,2\nA-1,USD,3\n')
    err = expect_error(entry, tmp_path, p, line=5)
    msg = str(err)
    assert "A-1" in msg and "2" in msg and "5" in msg


def test_first_repeat_triggers_failure(tmp_path, entry):
    p = write_csv(tmp_path, HEADER + "A-1,USD,1\nA-1,USD,2\nA-1,USD,3\n")
    expect_error(entry, tmp_path, p, line=3)


def test_case_and_whitespace_distinct_ids(tmp_path, entry):
    p = write_csv(tmp_path, HEADER + "a,USD,1\nA,USD,2\n a ,USD,3\n")
    assert result_of(entry, tmp_path, p) == [
        {"id": "a", "currency": "USD", "amount": 100},
        {"id": "A", "currency": "USD", "amount": 200},
        {"id": " a ", "currency": "USD", "amount": 300},
    ]


# ------------------------------------------------- structural / value failures

@pytest.mark.parametrize(
    "row,line",
    [
        ('"A-1,USD,1\n', 2),  # unclosed quote
        ('A-1",USD,1\n', 2),  # quote inside unquoted field
        ('"A-1"x,USD,1\n', 2),  # junk after closing quote
        ("A-1,USD\n", 2),  # too few fields
        ("A-1,USD,1,extra\n", 2),  # too many fields
        ("A-1,USD,\n", 2),  # missing required value
        (",,\n", 2),  # delimiter-only row is a record, not a blank line
    ],
)
def test_structural_row_failures(tmp_path, entry, row, line):
    p = write_csv(tmp_path, HEADER + row)
    expect_error(entry, tmp_path, p, line=line)


@pytest.mark.parametrize("row", ["A-1,USD,abc\n", "A-1,XYZ,1\n"])
def test_value_failures(tmp_path, entry, row):
    p = write_csv(tmp_path, HEADER + row)
    expect_error(entry, tmp_path, p, line=2)


@pytest.mark.parametrize(
    "header",
    ["id,amount\n", "id,id,amount\n", ",currency,amount\n", "ids,currency,amount\n"],
)
def test_bad_headers(tmp_path, entry, header):
    p = write_csv(tmp_path, header)
    expect_error(entry, tmp_path, p, line=1)


@pytest.mark.parametrize("content", [b"", b"\xef\xbb\xbf"])
def test_empty_and_bom_only_rejected(tmp_path, entry, content):
    p = tmp_path / "f.csv"
    p.write_bytes(content)
    with pytest.raises(CsvImportError):
        call_entry(entry, tmp_path, p)


# -------------------------------------- US3: atomic publication via import_file

def _snapshot(out):
    return {p.name: p.read_bytes() for p in out.iterdir()}


def _setup_prior(tmp_path):
    good = write_csv(tmp_path, HEADER + BODY + "\n", name="good.csv")
    out = tmp_path / "out"
    import_file(good, out)
    (out / "keep.txt").write_bytes(b"keep")
    return out, _snapshot(out)


def _assert_intact(out, before):
    assert _snapshot(out) == before  # prior result byte-for-byte, no staging artifacts
    assert "invoices.json" in before


def test_import_file_success_replaces_and_keeps_unrelated(tmp_path):
    ret = import_file(write_csv(tmp_path, HEADER + BODY + "\n", name="a.csv"), (out := tmp_path / "out"))
    (out / "keep.txt").write_bytes(b"keep")
    assert ret == out / "invoices.json"
    assert json.loads(ret.read_text(encoding="utf-8")) == EXPECTED
    ret2 = import_file(write_csv(tmp_path, HEADER + "B-1,USD,7\n", name="b.csv"), out)
    assert json.loads(ret2.read_text(encoding="utf-8")) == [
        {"id": "B-1", "currency": "USD", "amount": 700}
    ]  # replaced, not appended
    assert (out / "keep.txt").read_bytes() == b"keep"
    assert {p.name for p in out.iterdir()} == {"invoices.json", "keep.txt"}


def test_import_file_creates_missing_parents(tmp_path):
    out = tmp_path / "deep" / "nest"
    ret = import_file(write_csv(tmp_path, HEADER + BODY + "\n"), out)
    assert ret == out / "invoices.json"
    assert json.loads(ret.read_text(encoding="utf-8")) == EXPECTED


def test_import_file_out_dir_is_file(tmp_path):
    target = tmp_path / "blocker.txt"
    target.write_bytes(b"x")
    with pytest.raises(CsvImportError):
        import_file(write_csv(tmp_path, HEADER + BODY + "\n"), target)


def test_atomic_duplicate_preserves_prior_then_retry(tmp_path):
    out, before = _setup_prior(tmp_path)
    dup = write_csv(tmp_path, HEADER + "A-1,USD,1\nA-2,USD,2\nA-1,USD,3\n", name="dup.csv")
    with pytest.raises(CsvImportError):
        import_file(dup, out)  # no accepted prefix, no partial result
    _assert_intact(out, before)
    ret = import_file(write_csv(tmp_path, HEADER + "B-1,USD,7\n", name="ok.csv"), out)
    assert json.loads(ret.read_text(encoding="utf-8")) == [
        {"id": "B-1", "currency": "USD", "amount": 700}
    ]


@pytest.mark.parametrize(
    "content",
    [
        'id,currency,amount\n"A-1,USD,1\n',  # malformed CSV
        "id,currency,amount\nA-1,USD,abc\n",  # invalid invoice
        "",  # zero-byte source
    ],
)
def test_no_publish_on_failure(tmp_path, content):
    p = write_csv(tmp_path, content)
    out = tmp_path / "out"
    with pytest.raises(CsvImportError):
        import_file(p, out)
    assert list(out.iterdir()) == []  # no result, no temporary artifacts


def test_replace_failure_is_recoverable(tmp_path, monkeypatch):
    out, before = _setup_prior(tmp_path)
    nxt = write_csv(tmp_path, HEADER + "C-1,USD,9\n", name="next.csv")

    def boom(*a, **k):
        raise OSError("replace denied")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(CsvImportError):
        import_file(nxt, out)
    _assert_intact(out, before)
    monkeypatch.undo()
    ret = import_file(nxt, out)  # later valid retry succeeds
    assert json.loads(ret.read_text(encoding="utf-8")) == [
        {"id": "C-1", "currency": "USD", "amount": 900}
    ]


def test_staging_creation_failure(tmp_path, monkeypatch):
    out, before = _setup_prior(tmp_path)
    nxt = write_csv(tmp_path, HEADER + "D-1,USD,1\n", name="next.csv")

    def boom(*a, **k):
        raise OSError("temp denied")

    monkeypatch.setattr(tempfile, "mkstemp", boom)
    monkeypatch.setattr(tempfile, "NamedTemporaryFile", boom, raising=False)
    with pytest.raises(CsvImportError):
        import_file(nxt, out)
    _assert_intact(out, before)


def test_staging_write_failure(tmp_path, monkeypatch):
    out, before = _setup_prior(tmp_path)
    nxt = write_csv(tmp_path, HEADER + "E-1,USD,2\n", name="next.csv")
    real_open = builtins.open

    def poisoned_open(file, mode="r", *a, **k):
        if mode and any(m in mode for m in "wx+"):
            try:
                p = Path(file)
            except TypeError:
                raise OSError("staging write denied")
            if p.parent == out and p.name != "invoices.json":
                raise OSError("staging write denied")
        return real_open(file, mode, *a, **k)

    def boom_fd(*a, **k):
        raise OSError("staging fd denied")

    monkeypatch.setattr(builtins, "open", poisoned_open)
    monkeypatch.setattr(os, "fdopen", boom_fd, raising=False)
    with pytest.raises(CsvImportError):
        import_file(nxt, out)
    _assert_intact(out, before)


def test_serialization_failure_is_recoverable(tmp_path, monkeypatch):
    out, before = _setup_prior(tmp_path)
    nxt = write_csv(tmp_path, HEADER + "F-1,USD,3\n", name="next.csv")

    def boom(*a, **k):
        raise OSError("serialize denied")

    monkeypatch.setattr(json, "dump", boom)
    monkeypatch.setattr(json, "dumps", boom)
    with pytest.raises(CsvImportError):
        import_file(nxt, out)
    _assert_intact(out, before)
    monkeypatch.undo()
    ret = import_file(nxt, out)
    assert json.loads(ret.read_text(encoding="utf-8")) == [
        {"id": "F-1", "currency": "USD", "amount": 300}
    ]
