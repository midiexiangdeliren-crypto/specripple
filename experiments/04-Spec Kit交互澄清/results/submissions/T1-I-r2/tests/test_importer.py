from pricing.importer import load_invoices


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
