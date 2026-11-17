import importlib
from datetime import date
from decimal import Decimal

import pytest

from pricing.discounts import Rule, apply_rules
from pricing.importer import load_invoices
from pricing.money import AmountError, exponent_of, format_amount, parse_amount
from pricing.proration import prorate


MODULE_NAMES = [
    "pricing",
    "pricing.discounts",
    "pricing.importer",
    "pricing.model",
    "pricing.money",
    "pricing.proration",
]


def test_pricing_modules_import():
    assert all(importlib.import_module(name) for name in MODULE_NAMES)


def test_exponent_of_returns_int():
    assert isinstance(exponent_of("USD"), int)


def test_parse_amount_returns_int():
    assert isinstance(parse_amount("12.34", "USD"), int)


def test_format_amount_returns_str():
    assert isinstance(format_amount(1234, "USD"), str)


def test_apply_rules_returns_typed_parts():
    final, entries = apply_rules(1000, [Rule("percent", Decimal("10"))])
    assert isinstance(final, int)
    assert isinstance(entries, list)


def test_load_invoices_returns_list(tmp_path):
    path = tmp_path / "invoices.csv"
    path.write_text("id,currency,amount\nA-1,USD,12.34\n", encoding="utf-8")
    assert isinstance(load_invoices(path), list)


def test_prorate_returns_int():
    result = prorate(
        1000,
        date(2024, 1, 1),
        date(2024, 1, 2),
        date(2024, 1, 1),
        date(2024, 2, 1),
    )
    assert isinstance(result, int)


def test_invalid_amount_raises_amount_error():
    with pytest.raises(AmountError):
        parse_amount("not-a-number", "USD")
