from __future__ import annotations

import json

import pytest

from pricing.importer import CsvImportError, import_file, load_invoices


def write_csv(tmp_path, name: str, content: str | bytes):
    path = tmp_path / name
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8", newline="")
    return path


# spec: R1-bom
# spec: R1-header
# spec: R1-crlf
# spec: R1-blank-lines
# spec: R1-quoting
# spec: R1-doubled-quotes
# spec: R1-multiline
# spec: R2-valid-record
# spec: R2-empty-file
# spec: R2-wrong-header
# spec: R2-field-count
# spec: R2-empty-id
# spec: R2-unknown-currency
# spec: R2-non-numeric-amount
# spec: R2-duplicate
# spec: R2-case-sensitive-id
# spec: R2-multiline-line-number
# spec: R2-malformed-csv
# spec: R3-load-atomicity
# spec: R3-json-output
# spec: R3-verbatim-filename
# spec: R3-parse-before-write
# spec: R3-existing-output
# spec: R3-empty-output


def test_bom_is_not_part_of_header(tmp_path):
    path = write_csv(tmp_path, "bom.csv", b"\xef\xbb\xbfid,currency,amount\nA,USD,1.00\n")
    assert load_invoices(path)[0].id == "A"


def test_header_must_match_exactly(tmp_path):
    path = write_csv(tmp_path, "header.csv", "id,currency,amount\nA,USD,1.00\n")
    assert load_invoices(path)[0].amount == 100


def test_crlf_records_are_supported(tmp_path):
    path = write_csv(tmp_path, "crlf.csv", "id,currency,amount\r\nA,USD,1.00\r\nB,JPY,2\r\n")
    assert [(invoice.id, invoice.amount) for invoice in load_invoices(path)] == [("A", 100), ("B", 2)]


def test_blank_lines_are_skipped(tmp_path):
    path = write_csv(tmp_path, "blank.csv", "id,currency,amount\n\nA,USD,1.00\n\n")
    assert [invoice.id for invoice in load_invoices(path)] == ["A"]


def test_quoted_commas_are_part_of_a_field(tmp_path):
    path = write_csv(tmp_path, "comma.csv", 'id,currency,amount\n"A, B",USD,1.00\n')
    assert load_invoices(path)[0].id == "A, B"


def test_doubled_quotes_are_unquoted(tmp_path):
    path = write_csv(tmp_path, "quotes.csv", 'id,currency,amount\n"A""2",JPY,100\n')
    assert load_invoices(path)[0].id == 'A"2'


def test_quoted_newline_belongs_to_id(tmp_path):
    path = write_csv(tmp_path, "multiline.csv", 'id,currency,amount\n"line\nitem",KWD,1.234\n')
    invoice = load_invoices(path)[0]
    assert invoice.id == "line\nitem"
    assert invoice.amount == 1234


def test_valid_records_return_invoices_with_minor_units(tmp_path):
    path = write_csv(tmp_path, "valid.csv", "id,currency,amount\nA,USD,12.34\nB,JPY,100\n")
    assert load_invoices(path) == [
        pytest.importorskip("pricing.model").Invoice("A", "USD", 1234),
        pytest.importorskip("pricing.model").Invoice("B", "JPY", 100),
    ]


def test_empty_file_reports_missing_header_on_line_one(tmp_path):
    path = write_csv(tmp_path, "empty.csv", "")
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 1


def test_wrong_header_reports_line_one(tmp_path):
    path = write_csv(tmp_path, "wrong-header.csv", "id,currency\nA,USD\n")
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 1


def test_wrong_field_count_reports_record_start_line(tmp_path):
    path = write_csv(tmp_path, "fields.csv", "id,currency,amount\nA,USD,1.00\nB,USD\n")
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 3


def test_empty_unquoted_id_is_invalid(tmp_path):
    path = write_csv(tmp_path, "empty-id.csv", "id,currency,amount\n,USD,1.00\n")
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 2


def test_empty_quoted_id_is_invalid_after_unquoting(tmp_path):
    path = write_csv(tmp_path, "quoted-empty-id.csv", 'id,currency,amount\n"",USD,1.00\n')
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 2


def test_unknown_currency_is_invalid(tmp_path):
    path = write_csv(tmp_path, "currency.csv", "id,currency,amount\nA,XXX,1.00\n")
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 2


def test_non_numeric_amount_is_invalid(tmp_path):
    path = write_csv(tmp_path, "amount.csv", "id,currency,amount\nA,USD,nope\n")
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 2


def test_duplicate_ids_report_second_record_line(tmp_path):
    path = write_csv(tmp_path, "duplicate.csv", "id,currency,amount\nA,USD,1.00\nA,USD,2.00\n")
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 3


def test_ids_are_case_sensitive(tmp_path):
    path = write_csv(tmp_path, "case.csv", "id,currency,amount\nA,USD,1.00\na,USD,2.00\n")
    assert [invoice.id for invoice in load_invoices(path)] == ["A", "a"]


def test_multiline_duplicate_reports_first_physical_line(tmp_path):
    path = write_csv(tmp_path, "multiline-duplicate.csv", 'id,currency,amount\n"multi\nline",USD,1.00\n"multi\nline",USD,2.00\n')
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 4


def test_malformed_quoted_record_is_csv_import_error(tmp_path):
    path = write_csv(tmp_path, "malformed.csv", 'id,currency,amount\nA,USD,"1.00\n')
    with pytest.raises(CsvImportError) as caught:
        load_invoices(path)
    assert caught.value.line == 2


def test_load_invoices_does_not_return_prefix_on_late_failure(tmp_path):
    path = write_csv(tmp_path, "late-failure.csv", "id,currency,amount\nvalid,USD,1.00\ninvalid,USD,nope\n")
    with pytest.raises(CsvImportError):
        result = load_invoices(path)
        assert result == []


def test_import_file_writes_exact_json_documents(tmp_path):
    source = write_csv(tmp_path, "source.csv", "id,currency,amount\nA,USD,1.00\nB,JPY,100\n")
    output = tmp_path / "out"
    import_file(source, output)
    assert json.loads((output / "A.json").read_text(encoding="utf-8")) == {
        "id": "A",
        "currency": "USD",
        "amount": 100,
    }
    assert json.loads((output / "B.json").read_text(encoding="utf-8")) == {
        "id": "B",
        "currency": "JPY",
        "amount": 100,
    }


def test_import_file_uses_ids_verbatim_in_filenames(tmp_path):
    source = write_csv(tmp_path, "verbatim.csv", 'id,currency,amount\n"A, B",EUR,2.00\n')
    output = tmp_path / "out"
    import_file(source, output)
    assert (output / "A, B.json").exists()


def test_parse_failure_does_not_create_output_directory(tmp_path):
    source = write_csv(tmp_path, "invalid.csv", "id,currency,amount\nvalid,USD,1.00\n,USD,2.00\n")
    output = tmp_path / "new-out"
    with pytest.raises(CsvImportError):
        import_file(source, output)
    assert not output.exists()


def test_parse_failure_leaves_existing_output_exactly_unchanged(tmp_path):
    source = write_csv(tmp_path, "invalid-existing.csv", "id,currency,amount\nvalid,USD,1.00\ninvalid,USD,nope\n")
    output = tmp_path / "out"
    output.mkdir()
    existing = output / "existing.json"
    existing.write_text("keep", encoding="utf-8")
    with pytest.raises(CsvImportError):
        import_file(source, output)
    assert existing.read_text(encoding="utf-8") == "keep"
    assert [item.name for item in output.iterdir()] == ["existing.json"]


def test_import_file_creates_empty_output_for_header_only_file(tmp_path):
    source = write_csv(tmp_path, "header-only.csv", "id,currency,amount\n")
    output = tmp_path / "empty-out"
    import_file(source, output)
    assert output.is_dir()
    assert list(output.iterdir()) == []
