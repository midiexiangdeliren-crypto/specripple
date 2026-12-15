import json

import pytest

from pricing.importer import CsvImportError, import_file, load_invoices


def write_csv(tmp_path, text, encoding="utf-8", name="invoices.csv"):
    path = tmp_path / name
    path.write_bytes(text.encode(encoding))
    return path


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


# --- Foundational: base parsing (T003) ---

def test_bom_crlf_parses(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\r\nINV-1,USD,10.50\r\n", encoding="utf-8-sig")
    invoices = load_invoices(path)
    assert [(i.id, i.currency, i.amount) for i in invoices] == [("INV-1", "USD", 1050)]


# --- US1: BOM / CRLF / LF / RFC 4180 quoting (T007-T009) ---

def test_bom_stripped_from_first_field(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\nA-1,USD,1.00\n", encoding="utf-8-sig")
    invoices = load_invoices(path)
    assert invoices[0].id == "A-1"


def test_crlf_and_lf_equivalent(tmp_path):
    text_rows = "A-1,USD,1.00\nA-2,JPY,7\n"
    crlf = load_invoices(write_csv(tmp_path, "id,currency,amount\r\n" + text_rows.replace("\n", "\r\n"), name="c.csv"))
    lf = load_invoices(write_csv(tmp_path, "id,currency,amount\n" + text_rows, name="l.csv"))
    assert [(i.id, i.currency, i.amount) for i in crlf] == [(i.id, i.currency, i.amount) for i in lf]
    assert all("\r" not in i.id for i in crlf)


def test_rfc4180_quoting(tmp_path):
    text = (
        'id,currency,amount\n'
        '"INV, 1",USD,10.50\n'
        'INV-2,JPY,"1000"\n'
        '"say ""hi""",USD,0.01\n'
    )
    invoices = load_invoices(write_csv(tmp_path, text))
    assert [(i.id, i.currency, i.amount) for i in invoices] == [
        ("INV, 1", "USD", 1050),
        ("INV-2", "JPY", 1000),
        ('say "hi"', "USD", 1),
    ]


def test_quoted_field_with_embedded_newline(tmp_path):
    text = 'id,currency,amount\n"line1\nline2",USD,1.00\nNEXT,JPY,5\n'
    invoices = load_invoices(write_csv(tmp_path, text))
    assert invoices[0].id == "line1\nline2"
    assert invoices[1].id == "NEXT"


# --- US2: duplicates and field counts (T013-T015, T004) ---

def test_duplicate_id_rejected_with_second_occurrence_line(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\nA-1,USD,1.00\nA-2,JPY,5\nA-1,EUR,2.00\n")
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    assert "A-1" in str(exc.value)
    assert exc.value.line == 4  # second occurrence starts on physical line 4
    assert not out.exists()


def test_unique_ids_no_error(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\nA-1,USD,1.00\nA-2,USD,2.00\n")
    out = tmp_path / "out"
    import_file(path, out)
    assert sorted(p.name for p in out.iterdir()) == ["A-1.json", "A-2.json"]


def test_duplicate_after_quoted_newline_reports_text_editor_line(tmp_path):
    text = 'id,currency,amount\n"a\nb",USD,1.00\nA-1,JPY,5\nA-1,EUR,2.00\n'
    path = write_csv(tmp_path, text)
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    # record "a\nb" spans lines 2-3; A-1 first on 4; duplicate starts on 5
    assert exc.value.line == 5


def test_field_count_mismatch(tmp_path):
    text = "id,currency,amount\nA-1,USD,1.00\nA-2,JPY\n"
    path = write_csv(tmp_path, text)
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    assert "expected 3" in str(exc.value) and "got 2" in str(exc.value)
    assert exc.value.line == 3  # record's first physical line
    assert not out.exists()


def test_field_count_too_many(tmp_path):
    text = "id,currency,amount\nA-1,USD,1.00,extra\n"
    path = write_csv(tmp_path, text)
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    assert exc.value.line == 2
    assert not out.exists()


def test_bad_amount_reports_line(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\nA-1,USD,abc\n")
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    assert exc.value.line == 2
    assert not out.exists()


def test_unknown_currency_reports_line(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\nA-1,XXX,1.00\n")
    out = tmp_path / "out"
    with pytest.raises(CsvImportError) as exc:
        import_file(path, out)
    assert exc.value.line == 2


# --- US3: atomic output (T019-T022) ---

def test_success_writes_one_json_per_record(tmp_path):
    path = write_csv(tmp_path, 'id,currency,amount\r\n"INV, 1",USD,10.50\r\nINV-2,JPY,"1000"\r\n', encoding="utf-8-sig")
    out = tmp_path / "out"
    import_file(path, out)
    assert (out / "INV, 1.json").read_text(encoding="utf-8") == json.dumps(
        {"id": "INV, 1", "currency": "USD", "amount": 1050}
    )
    assert json.loads((out / "INV-2.json").read_text(encoding="utf-8")) == {
        "id": "INV-2",
        "currency": "JPY",
        "amount": 1000,
    }


def test_failure_leaves_out_dir_untouched(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\nA-1,USD,1.00\nA-1,USD,2.00\n")
    out = tmp_path / "out"
    out.mkdir()
    (out / "prev.json").write_text("prior", encoding="utf-8")
    for bad in (
        "id,currency,amount\nA-1,USD,1.00\nA-1,USD,2.00\n",  # duplicate
        "id,currency,amount\nA-1,USD\n",                     # field count
        "id,currency,amount\nA-1,USD,abc\n",                 # bad amount
        "id,currency,amount\nA-1,XXX,1.00\n",                # unknown currency
    ):
        bad_path = write_csv(tmp_path, bad, name="bad.csv")
        with pytest.raises(CsvImportError):
            import_file(bad_path, out)
        assert (out / "prev.json").read_text(encoding="utf-8") == "prior"
        assert list(out.iterdir()) == [out / "prev.json"]


def test_failure_missing_file_leaves_out_dir_untouched(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "prev.json").write_text("prior", encoding="utf-8")
    with pytest.raises(CsvImportError) as exc:
        import_file(tmp_path / "missing.csv", out)
    assert exc.value.line is None
    assert (out / "prev.json").read_text(encoding="utf-8") == "prior"


def test_success_replaces_previous_output(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\nA-1,USD,1.00\n")
    out = tmp_path / "out"
    out.mkdir()
    (out / "stale.json").write_text("stale", encoding="utf-8")
    import_file(path, out)
    assert sorted(p.name for p in out.iterdir()) == ["A-1.json"]
    # deterministic re-import
    import_file(path, out)
    assert sorted(p.name for p in out.iterdir()) == ["A-1.json"]
    assert json.loads((out / "A-1.json").read_text(encoding="utf-8"))["amount"] == 100


def test_empty_file_succeeds_with_zero_records(tmp_path):
    path = write_csv(tmp_path, "", name="empty.csv")
    out = tmp_path / "out"
    import_file(path, out)
    assert list(out.iterdir()) == []


def test_header_only_succeeds_and_clears_previous(tmp_path):
    path = write_csv(tmp_path, "id,currency,amount\n")
    out = tmp_path / "out"
    out.mkdir()
    (out / "stale.json").write_text("stale", encoding="utf-8")
    import_file(path, out)
    assert list(out.iterdir()) == []
