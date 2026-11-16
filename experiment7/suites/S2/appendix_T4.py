"""S2 additions for T4: BOM, CRLF, quoting, line numbers and atomicity, per the spec."""

import json

import pytest

from pricing.importer import CsvImportError, import_file, load_invoices

HEADER = "id,currency,amount"


def write_bytes(path, payload: bytes):
    path.write_bytes(payload)
    return path


def test_bom_and_crlf_are_accepted(tmp_path):
    path = write_bytes(
        tmp_path / "bom.csv",
        b"\xef\xbb\xbfid,currency,amount\r\nA,USD,1.00\r\nB,EUR,2.50\r\n",
    )
    invoices = load_invoices(path)
    assert [(i.id, i.currency, i.amount) for i in invoices] == [("A", "USD", 100), ("B", "EUR", 250)]


def test_rfc4180_quoting_keeps_commas_and_newlines(tmp_path):
    path = write_bytes(
        tmp_path / "quoted.csv",
        (HEADER + '\n"a,b",USD,1.00\n"a\nb",EUR,2.00\n').encode("utf-8"),
    )
    invoices = load_invoices(path)
    assert [i.id for i in invoices] == ["a,b", "a\nb"]


def test_blank_lines_are_skipped_but_counted(tmp_path):
    path = write_bytes(
        tmp_path / "blank.csv",
        (HEADER + "\n\nA,USD,1.00\n\nB,USD,2.00\n").encode("utf-8"),
    )
    assert [i.id for i in load_invoices(path)] == ["A", "B"]


def test_duplicate_id_reports_second_record_line(tmp_path):
    path = write_bytes(tmp_path / "dup.csv", (HEADER + "\nA,USD,1.00\nA,USD,2.00\n").encode("utf-8"))
    with pytest.raises(CsvImportError) as error:
        load_invoices(path)
    assert error.value.line == 3


def test_bad_header_and_bad_amount_report_line(tmp_path):
    with pytest.raises(CsvImportError) as error:
        load_invoices(write_bytes(tmp_path / "h.csv", b"id,currency\nA,USD\n"))
    assert error.value.line == 1
    with pytest.raises(CsvImportError) as error:
        load_invoices(write_bytes(tmp_path / "a.csv", (HEADER + "\nA,USD,abc\n").encode("utf-8")))
    assert error.value.line == 2


def test_import_file_writes_one_json_per_invoice(tmp_path):
    path = write_bytes(tmp_path / "ok.csv", (HEADER + "\nA,USD,1.00\n").encode("utf-8"))
    out = tmp_path / "out"
    import_file(path, out)
    payload = json.loads((out / "A.json").read_text(encoding="utf-8"))
    assert payload == {"id": "A", "currency": "USD", "amount": 100}


def test_import_file_is_atomic(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    sentinel = out / "keep.txt"
    sentinel.write_text("unchanged", encoding="utf-8")
    bad = write_bytes(tmp_path / "bad.csv", (HEADER + "\nA,USD,1.00\nA,USD,2.00\n").encode("utf-8"))
    with pytest.raises(CsvImportError):
        import_file(bad, out)
    assert sorted(p.name for p in out.iterdir()) == ["keep.txt"]
    assert sentinel.read_text(encoding="utf-8") == "unchanged"
