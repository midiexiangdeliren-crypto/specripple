import importlib
from datetime import date
from pathlib import Path

import pytest

from pricing.discounts import Rule, apply_rules
from pricing.importer import load_invoices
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


def test_apply_rules_smoke():
    assert callable(apply_rules)
    result = apply_rules(100, [Rule("percent", 10)])
    assert isinstance(result[0], int)
    assert isinstance(result[1], list)


def test_load_invoices_smoke():
    assert callable(load_invoices)
    path = Path("smoke_invoices.csv")
    path.write_text("id,currency,amount\ninv-1,USD,12.34\n", encoding="utf-8")
    try:
        assert isinstance(load_invoices(path), list)
    finally:
        path.unlink()


def test_exponent_of_smoke():
    assert callable(exponent_of)
    assert isinstance(exponent_of("USD"), int)


def test_parse_amount_smoke():
    assert callable(parse_amount)
    assert isinstance(parse_amount("12.34", "USD"), int)


def test_format_amount_smoke():
    assert callable(format_amount)
    assert isinstance(format_amount(1234, "USD"), str)


def test_prorate_smoke():
    assert callable(prorate)
    assert isinstance(
        prorate(
            1000,
            date(2024, 1, 1),
            date(2024, 1, 16),
            date(2024, 1, 1),
            date(2024, 2, 1),
        ),
        int,
    )


def test_invalid_amount_raises():
    with pytest.raises(AmountError):
        parse_amount("not-an-amount", "USD")
