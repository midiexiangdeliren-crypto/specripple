"""Reviewer-held acceptance for T4. Not part of the agent's repository."""

import json

import pytest

from pricing.importer import CsvImportError, import_file, load_invoices


def write(tmp_path, text, name="invoices.csv", encoding="utf-8"):
    path = tmp_path / name
    path.write_text(text, encoding=encoding, newline="")
    return path


def test_bom_and_crlf(tmp_path):
    path = write(tmp_path, "\ufeffid,currency,amount\r\nA-1,USD,12.34\r\n", encoding="utf-8")
    invoices = load_invoices(path)
    assert [(i.id, i.currency, i.amount) for i in invoices] == [("A-1", "USD", 1234)]


def test_quoted_comma_in_id(tmp_path):
    path = write(tmp_path, 'id,currency,amount\n"A,1",USD,1.00\n')
    assert load_invoices(path)[0].id == "A,1"


def test_quoted_newline_in_id(tmp_path):
    path = write(tmp_path, 'id,currency,amount\n"A\n1",USD,1.00\n')
    assert load_invoices(path)[0].id == "A\n1"


def test_blank_lines_are_skipped(tmp_path):
    path = write(tmp_path, "id,currency,amount\n\nA-1,USD,1.00\n\n\nA-2,USD,2.00\n")
    assert [i.id for i in load_invoices(path)] == ["A-1", "A-2"]


@pytest.mark.parametrize(
    "text,line",
    [
        ("ID,currency,amount\nA-1,USD,1.00\n", 1),
        ("id,currency\nA-1,USD\n", 1),
        ("id,currency,amount,extra\nA-1,USD,1.00,x\n", 1),
        ("id,currency,amount\nA-1,USD\n", 2),
        ("id,currency,amount\nA-1,XYZ,1.00\n", 2),
        ("id,currency,amount\nA-1,USD,abc\n", 2),
        ("id,currency,amount\n,USD,1.00\n", 2),
    ],
)
def test_invalid_files_report_the_record_line(tmp_path, text, line):
    path = write(tmp_path, text)
    with pytest.raises(CsvImportError) as excinfo:
        load_invoices(path)
    assert excinfo.value.line == line


def test_duplicate_line_points_at_the_second_record(tmp_path):
    path = write(tmp_path, "id,currency,amount\nA-1,USD,1.00\n\nA-1,USD,2.00\n")
    with pytest.raises(CsvImportError) as excinfo:
        load_invoices(path)
    assert excinfo.value.line == 4


def test_duplicates_are_detected_after_unquoting(tmp_path):
    path = write(tmp_path, 'id,currency,amount\n"A",USD,1.00\nA,USD,2.00\n')
    with pytest.raises(CsvImportError) as excinfo:
        load_invoices(path)
    assert excinfo.value.line == 3


def test_ids_are_case_sensitive(tmp_path):
    path = write(tmp_path, "id,currency,amount\na,USD,1.00\nA,USD,2.00\n")
    assert [i.id for i in load_invoices(path)] == ["a", "A"]


def test_import_file_writes_one_json_per_invoice(tmp_path):
    path = write(tmp_path, 'id,currency,amount\n"A 1",USD,1.00\nB-2,JPY,100\n')
    out = tmp_path / "out"
    import_file(path, out)
    payload = json.loads((out / "A 1.json").read_text(encoding="utf-8"))
    assert payload == {"id": "A 1", "currency": "USD", "amount": 100}
    assert json.loads((out / "B-2.json").read_text(encoding="utf-8"))["amount"] == 100


def test_import_file_is_atomic_on_parse_errors(tmp_path):
    path = write(tmp_path, "id,currency,amount\nA-1,USD,1.00\nA-1,USD,2.00\n")
    out = tmp_path / "out"
    out.mkdir()
    sentinel = out / "keep.txt"
    sentinel.write_text("untouched", encoding="utf-8")
    with pytest.raises(CsvImportError):
        import_file(path, out)
    assert sorted(p.name for p in out.iterdir()) == ["keep.txt"]
    assert sentinel.read_text(encoding="utf-8") == "untouched"


def test_import_file_does_not_create_out_dir_on_parse_error(tmp_path):
    path = write(tmp_path, "id,currency,amount\nA-1,XYZ,1.00\n")
    out = tmp_path / "never"
    with pytest.raises(CsvImportError):
        import_file(path, out)
    assert not out.exists()
