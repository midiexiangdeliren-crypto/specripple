import importlib

import pytest

from pricing.discounts import Rule, apply_rules
from pricing.importer import import_file, load_invoices
from pricing.money import AmountError, exponent_of, format_amount, parse_amount
from pricing.proration import prorate


@pytest.mark.parametrize(
    "module_name",
    [
        "pricing",
        "pricing.discounts",
        "pricing.importer",
        "pricing.model",
        "pricing.money",
        "pricing.proration",
    ],
)
def test_pricing_modules_import(module_name):
    assert importlib.import_module(module_name)


def test_money_functions_are_callable():
    assert callable(exponent_of)
    assert callable(parse_amount)
    assert callable(format_amount)


def test_exponent_of_returns_int():
    assert isinstance(exponent_of("USD"), int)


def test_parse_amount_returns_int():
    assert isinstance(parse_amount("12.34", "USD"), int)


def test_format_amount_returns_str():
    assert isinstance(format_amount(1234, "USD"), str)


def test_invalid_amount_raises_amount_error():
    with pytest.raises(AmountError):
        parse_amount("not-an-amount", "USD")


def test_prorate_returns_int():
    from datetime import date

    assert callable(prorate)
    assert isinstance(
        prorate(100, date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1), date(2024, 2, 1)),
        int,
    )


def test_apply_rules_returns_typed_items():
    assert callable(apply_rules)
    amount, entries = apply_rules(100, [Rule("fixed", 1, code="x")])
    assert isinstance(amount, int)
    assert isinstance(entries, list)


def test_load_invoices_returns_list(tmp_path):
    assert callable(load_invoices)
    source = tmp_path / "invoices.csv"
    source.write_text("id,currency,amount\nA,USD,1.00\n", encoding="utf-8")
    assert isinstance(load_invoices(source), list)


def test_import_file_accepts_valid_input(tmp_path):
    assert callable(import_file)
    source = tmp_path / "invoices.csv"
    output = tmp_path / "out"
    source.write_text("id,currency,amount\nA,USD,1.00\n", encoding="utf-8")
    import_file(source, output)
