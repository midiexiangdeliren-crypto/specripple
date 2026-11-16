# spec: R1 — Encoding is UTF-8; a leading BOM is allowed and is not part of the header.
def test_utf8_bom_header_is_accepted(tmp_path):
    from pricing.importer import load_invoices

    path = tmp_path / "invoices.csv"
    path.write_bytes(b"\xef\xbb\xbfid,currency,amount\ninv-1,USD,10.00\n")

    invoices = load_invoices(path)

    assert len(invoices) == 1
    assert invoices[0].id == "inv-1"
    assert invoices[0].currency == "USD"
    assert invoices[0].amount == 1000


# spec: R1 — Line endings may be LF or CRLF.
def test_crlf_line_endings_are_accepted(tmp_path):
    from pricing.importer import load_invoices

    path = tmp_path / "invoices.csv"
    path.write_bytes(b"id,currency,amount\r\ninv-1,USD,10.00\r\n")

    invoices = load_invoices(path)

    assert len(invoices) == 1
    assert invoices[0].amount == 1000


# spec: R1 — The header must be exactly `id,currency,amount` (case-sensitive, no extra columns).
def test_wrong_header_raises_at_line_one(tmp_path):
    from pricing.importer import CsvImportError, load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text("ID,currency,amount\ninv-1,USD,10.00\n", encoding="utf-8")

    with pytest.raises(CsvImportError) as error:
        load_invoices(path)

    assert error.value.line == 1


# spec: R2 — Errors include wrong or missing header (line 1).
def test_missing_header_raises_at_line_one(tmp_path):
    from pricing.importer import CsvImportError, load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text("", encoding="utf-8")

    with pytest.raises(CsvImportError) as error:
        load_invoices(path)

    assert error.value.line == 1


# spec: R1 — Blank lines are skipped but still count for line numbering.
def test_blank_lines_are_skipped_and_counted(tmp_path):
    from pricing.importer import load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text(
        "id,currency,amount\n\ninv-1,JPY,100\n",
        encoding="utf-8",
    )

    invoices = load_invoices(path)

    assert len(invoices) == 1
    assert invoices[0].amount == 100


# spec: R1 — Fields use RFC 4180 quoting: commas and newlines inside a quoted field belong to the field; doubled quotes inside a quoted field are one quote.
def test_quoted_fields_preserve_comma_newline_and_doubled_quote(tmp_path):
    from pricing.importer import load_invoices

    path = tmp_path / "invoices.csv"
    path.write_bytes(
        b'id,currency,amount\n"invoice,\n""7""",USD,10.00\n'
    )

    invoices = load_invoices(path)

    assert len(invoices) == 1
    assert invoices[0].id == 'invoice,\n"7"'


# spec: R2 — Every invalid file raises CsvImportError with .line set to the 1-based first physical line of the offending record (the header is line 1).
def test_wrong_number_of_fields_reports_record_line(tmp_path):
    from pricing.importer import CsvImportError, load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text(
        "id,currency,amount\n\ninv-1,USD\n",
        encoding="utf-8",
    )

    with pytest.raises(CsvImportError) as error:
        load_invoices(path)

    assert error.value.line == 3


# spec: R2 — Errors include empty `id` after unquoting.
def test_empty_unquoted_id_reports_line(tmp_path):
    from pricing.importer import CsvImportError, load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text('id,currency,amount\n"",USD,10.00\n', encoding="utf-8")

    with pytest.raises(CsvImportError) as error:
        load_invoices(path)

    assert error.value.line == 2


# spec: R2 — Errors include unknown currency.
def test_unknown_currency_reports_line(tmp_path):
    from pricing.importer import CsvImportError, load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text("id,currency,amount\ninv-1,XYZ,10.00\n", encoding="utf-8")

    with pytest.raises(CsvImportError) as error:
        load_invoices(path)

    assert error.value.line == 2


# spec: R2 — Errors include a non-numeric amount.
def test_non_numeric_amount_reports_line(tmp_path):
    from pricing.importer import CsvImportError, load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text("id,currency,amount\ninv-1,USD,ten\n", encoding="utf-8")

    with pytest.raises(CsvImportError) as error:
        load_invoices(path)

    assert error.value.line == 2


# spec: API facts — Only USD, EUR, JPY and KWD are known currencies; any other code is an error.
def test_each_known_currency_is_accepted(tmp_path):
    from pricing.importer import load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text(
        "id,currency,amount\n"
        "usd,USD,10.00\n"
        "eur,EUR,10.00\n"
        "jpy,JPY,100\n"
        "kwd,KWD,1.000\n",
        encoding="utf-8",
    )

    invoices = load_invoices(path)

    assert [invoice.currency for invoice in invoices] == ["USD", "EUR", "JPY", "KWD"]


# spec: API facts — CSV amounts are decimal text; the library stores integer minor units (10.00 USD -> 1000, 100 JPY -> 100).
def test_amounts_are_stored_as_integer_minor_units(tmp_path):
    from pricing.importer import load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text(
        "id,currency,amount\nusd,USD,10.00\njpy,JPY,100\n",
        encoding="utf-8",
    )

    invoices = load_invoices(path)

    assert [invoice.amount for invoice in invoices] == [1000, 100]
    assert all(isinstance(invoice.amount, int) for invoice in invoices)


# spec: R2 — `id` values are case-sensitive.
def test_ids_differing_only_by_case_are_distinct(tmp_path):
    from pricing.importer import load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text(
        "id,currency,amount\nInvoice,USD,1.00\ninvoice,USD,2.00\n",
        encoding="utf-8",
    )

    invoices = load_invoices(path)

    assert [invoice.id for invoice in invoices] == ["Invoice", "invoice"]


# spec: R2 — Two equal ids after unquoting are a duplicate: CsvImportError with .line pointing at the second record.
def test_duplicate_ids_after_unquoting_report_second_line(tmp_path):
    from pricing.importer import CsvImportError, load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text(
        'id,currency,amount\n"same",USD,1.00\nsame,USD,2.00\n',
        encoding="utf-8",
    )

    with pytest.raises(CsvImportError) as error:
        load_invoices(path)

    assert error.value.line == 3


# spec: R3 — `load_invoices(path)` either returns every invoice or raises; it never returns a prefix.
def test_load_invoices_does_not_return_prefix_on_invalid_later_record(tmp_path):
    from pricing.importer import CsvImportError, load_invoices

    path = tmp_path / "invoices.csv"
    path.write_text(
        "id,currency,amount\nvalid,USD,1.00\ninvalid,USD,nope\n",
        encoding="utf-8",
    )

    with pytest.raises(CsvImportError):
        load_invoices(path)


# spec: R3 — `import_file(path, out_dir)`: parse first, then write one JSON file per invoice, named `<id>.json` (the id is used verbatim; ids may contain spaces or commas), containing exactly the keys `id`, `currency`, `amount` with the amount as an integer.
def test_import_file_writes_json_using_verbatim_id_and_integer_amount(tmp_path):
    import json

    from pricing.importer import import_file

    path = tmp_path / "invoices.csv"
    out_dir = tmp_path / "out"
    path.write_text(
        'id,currency,amount\n"invoice, one",USD,10.00\n',
        encoding="utf-8",
    )

    result = import_file(path, out_dir)

    assert result is None
    data = json.loads((out_dir / "invoice, one.json").read_text(encoding="utf-8"))
    assert set(data) == {"id", "currency", "amount"}
    assert data == {"id": "invoice, one", "currency": "USD", "amount": 1000}
    assert isinstance(data["amount"], int)


# spec: R3 — If parsing fails, `out_dir` must be left exactly as it was — no new files, no partial writes.
def test_import_file_leaves_existing_output_unchanged_when_parsing_fails(tmp_path):
    from pricing.importer import CsvImportError, import_file

    path = tmp_path / "invoices.csv"
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    existing_file = out_dir / "keep.txt"
    existing_file.write_text("unchanged", encoding="utf-8")
    before = {
        item.name: (item.is_dir(), item.read_bytes() if item.is_file() else None)
        for item in out_dir.iterdir()
    }
    path.write_text(
        "id,currency,amount\nvalid,USD,1.00\ninvalid,USD,not-a-number\n",
        encoding="utf-8",
    )

    with pytest.raises(CsvImportError):
        import_file(path, out_dir)

    after = {
        item.name: (item.is_dir(), item.read_bytes() if item.is_file() else None)
        for item in out_dir.iterdir()
    }
    assert after == before


import pytest
