import pytest

from pricing.importer import CsvImportError, ImportResult, import_file, load_invoices


def test_load_plain_csv(tmp_path):
    path = tmp_path / "invoices.csv"
    path.write_text("id,currency,amount\nA-1,USD,12.34\nA-2,JPY,100\n", encoding="utf-8")
    invoices = load_invoices(path)
    assert [(i.id, i.currency, i.amount) for i in invoices] == [
        ("A-1", "USD", 1234),
        ("A-2", "JPY", 100),
    ]


def test_header_only_is_empty(tmp_path):
    path = tmp_path / "invoices.csv"
    path.write_text("id,currency,amount\n", encoding="utf-8")
    assert load_invoices(path) == []


CONTENT = "id,currency,amount\nA-1,USD,12.34\nA-2,JPY,100\n"


def _write_variants(tmp_path):
    bom_crlf = tmp_path / "bom_crlf.csv"
    bom_crlf.write_bytes(b"\xef\xbb\xbf" + CONTENT.replace("\n", "\r\n").encode("utf-8"))
    crlf = tmp_path / "crlf.csv"
    crlf.write_bytes(CONTENT.replace("\n", "\r\n").encode("utf-8"))
    lf = tmp_path / "lf.csv"
    lf.write_bytes(CONTENT.encode("utf-8"))
    return bom_crlf, crlf, lf


def test_us1_encodings_produce_identical_records(tmp_path):
    bom_crlf, crlf, lf = _write_variants(tmp_path)
    results = [
        import_file(p, tmp_path / f"out-{p.stem}") for p in (bom_crlf, crlf, lf)
    ]
    invoice_lists = [r.invoices for r in results]
    assert invoice_lists[0] == invoice_lists[1] == invoice_lists[2]
    assert [(i.id, i.currency, i.amount) for i in invoice_lists[0]] == [
        ("A-1", "USD", 1234),
        ("A-2", "JPY", 100),
    ]


def test_us1_bom_stripped_from_header(tmp_path):
    bom_crlf, _, _ = _write_variants(tmp_path)
    out = tmp_path / "out"
    result = import_file(bom_crlf, out)
    published = out / "invoices.csv"
    published_text = published.read_text(encoding="utf-8")
    assert published_text.startswith("id,currency,amount")
    assert not published_text.startswith("﻿")
    assert result.invoices[0].id == "A-1"


def test_us1_crlf_no_carriage_returns_no_phantom_rows(tmp_path):
    bom_crlf, _, _ = _write_variants(tmp_path)
    result = import_file(bom_crlf, tmp_path / "out")
    assert len(result.invoices) == 2
    for invoice in result.invoices:
        assert not invoice.id.endswith("\r")
        assert not invoice.currency.endswith("\r")


def test_us2_quoted_commas_keep_field_count(tmp_path):
    path = tmp_path / "q.csv"
    path.write_text(
        'id,currency,amount\n"A,1",USD,10\nA-2,USD,20\n', encoding="utf-8"
    )
    result = import_file(path, tmp_path / "out")
    assert [(i.id, i.currency, i.amount) for i in result.invoices] == [
        ("A,1", "USD", 1000),
        ("A-2", "USD", 2000),
    ]


def test_us2_doubled_quotes_unescaped(tmp_path):
    path = tmp_path / "q.csv"
    path.write_text(
        'id,currency,amount\nA-1,USD,"say ""hi"""\n', encoding="utf-8"
    )
    # amount field is not a number; use it only to check quoting on id column
    with pytest.raises(CsvImportError):
        import_file(path, tmp_path / "out")
    # proper file with a quoted id containing doubled quotes
    path.write_text(
        'id,currency,amount\n"say ""hi""",USD,10\n', encoding="utf-8"
    )
    result = import_file(path, tmp_path / "out")
    assert result.invoices[0].id == 'say "hi"'


def test_us2_embedded_newline_one_logical_record(tmp_path):
    path = tmp_path / "q.csv"
    path.write_text(
        'id,currency,amount\nA-1,"USD\nEUR",10\n', encoding="utf-8"
    )
    with pytest.raises(CsvImportError):
        import_file(path, tmp_path / "out")
    path.write_text(
        'id,currency,amount\nA-1,USD,10\nA-"2\nx",USD,20\n',
        encoding="utf-8",
    )
    result = import_file(path, tmp_path / "out")
    assert len(result.invoices) == 2
    assert result.invoices[0].id == "A-1"
    assert "\n" in result.invoices[1].id


def test_us3_duplicate_id_lines_3_and_7(tmp_path):
    rows = [
        "id,currency,amount",
        "X-2,USD,2",
        "ID-3,USD,3",
        "X-4,USD,4",
        "X-5,USD,5",
        "X-6,USD,6",
        "ID-3,USD,30",
        "X-8,USD,8",
    ]  # physical line 7 duplicates line 3
    path = tmp_path / "dup.csv"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    assert exc.value.line == 7
    assert "'ID-3'" in str(exc.value)
    assert "lines 3, 7" in str(exc.value)
    assert not out.exists()


def test_us3_multiple_duplicated_ids_each_reported(tmp_path):
    path = tmp_path / "dup.csv"
    path.write_text(
        "id,currency,amount\n"
        "X,USD,1\n"
        "Y,USD,2\n"
        "X,USD,1\n"
        "Y,USD,2\n",
        encoding="utf-8",
    )
    with pytest.raises(CsvImportError) as exc:
        import_file(path, tmp_path / "out")
    # first duplicate found is X on line 4 (second occurrence)
    assert exc.value.line == 4
    assert "'X'" in str(exc.value)
    assert "lines 2, 4" in str(exc.value)


def test_us3_unique_ids_import_cleanly(tmp_path):
    path = tmp_path / "ok.csv"
    path.write_text(CONTENT, encoding="utf-8")
    result = import_file(path, tmp_path / "out")
    assert isinstance(result, ImportResult)
    assert result.duplicates == {}


def test_us3_duplicate_lines_correct_with_quoted_newline(tmp_path):
    path = tmp_path / "dup.csv"
    path.write_text(
        'id,currency,amount\n'
        'Y,USD,1\n'
        '"Z\n2",USD,2\n'
        'Y,USD,1\n',
        encoding="utf-8",
    )
    with pytest.raises(CsvImportError) as exc:
        import_file(path, tmp_path / "out")
    assert exc.value.line == 4
    assert "'Y'" in str(exc.value)
    assert "lines 2, 4" in str(exc.value)


def test_us4_valid_import_produces_complete_output(tmp_path):
    path = tmp_path / "ok.csv"
    path.write_text(CONTENT, encoding="utf-8")
    out = tmp_path / "out"
    result = import_file(path, out)
    assert result.output_files == [out / "invoices.csv"]
    published = (out / "invoices.csv").read_text(encoding="utf-8")
    assert "A-1,USD,12.34" in published
    assert "A-2,JPY,100" in published


def test_us4_failure_leaves_prior_output_byte_identical(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    prior = out / "invoices.csv"
    prior.write_text("prior output\n", encoding="utf-8")
    path = tmp_path / "bad.csv"
    path.write_text("id,currency,amount\nA-1,USD,1,EXTRA\n", encoding="utf-8")
    with pytest.raises(CsvImportError):
        import_file(path, out)
    assert prior.read_bytes() == b"prior output\n"
    assert list(out.iterdir()) == [prior]


def test_us4_duplicate_failure_leaves_prior_output_untouched(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    prior = out / "invoices.csv"
    prior.write_text("prior output\n", encoding="utf-8")
    path = tmp_path / "bad.csv"
    path.write_text(
        "id,currency,amount\nA-1,USD,1\nA-1,USD,2\n", encoding="utf-8"
    )
    with pytest.raises(CsvImportError):
        import_file(path, out)
    assert prior.read_bytes() == b"prior output\n"
    assert list(out.iterdir()) == [prior]


def test_us4_failure_does_not_create_out_dir(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("id,currency,amount\nA-1,USD,1,EXTRA\n", encoding="utf-8")
    out = tmp_path / "missing"
    with pytest.raises(CsvImportError):
        import_file(path, out)
    assert not out.exists()


def test_t013_zero_byte_file_raises_line_1(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_bytes(b"")
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    assert exc.value.line == 1
    assert not out.exists()


def test_t013_header_only_succeeds_with_empty_result(tmp_path):
    path = tmp_path / "header.csv"
    path.write_text("id,currency,amount\n", encoding="utf-8")
    out = tmp_path / "out"
    result = import_file(path, out)
    assert result.invoices == []
    assert (out / "invoices.csv").exists()


def test_t013_first_malformed_row_aborts_with_line_number(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text(
        "id,currency,amount\n"
        "A-1,USD,1\n"
        "A-2,USD,not-a-number\n"
        "A-3,USD,3\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    assert exc.value.line == 3
    assert not out.exists()


def test_t013_unknown_currency_reports_line(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("id,currency,amount\nA-1,GBP,1\n", encoding="utf-8")
    with pytest.raises(CsvImportError) as exc:
        import_file(path, tmp_path / "out")
    assert exc.value.line == 2


def test_t013_wrong_field_count_reports_line(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("id,currency,amount\nA-1,USD\n", encoding="utf-8")
    with pytest.raises(CsvImportError) as exc:
        import_file(path, tmp_path / "out")
    assert exc.value.line == 2
    assert "expected 3 fields, got 2" in str(exc.value)


def test_t013_nonexistent_input_clear_error_no_output(tmp_path):
    out = tmp_path / "out"
    with pytest.raises(CsvImportError):
        import_file(tmp_path / "nope.csv", out)
    assert not out.exists()
