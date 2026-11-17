import importlib
from datetime import date
from decimal import Decimal

import pytest

from pricing.discounts import Rule, apply_rules
from pricing.importer import load_invoices
from pricing.money import (
    AmountError,
    allocate,
    convert,
    exponent_of,
    format_amount,
    parse_amount,
)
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


def test_exponent_of():
    assert callable(exponent_of)
    assert isinstance(exponent_of("USD"), int)


def test_parse_amount():
    assert callable(parse_amount)
    assert isinstance(parse_amount("12.34", "USD"), int)


def test_format_amount():
    assert callable(format_amount)
    assert isinstance(format_amount(1234, "USD"), str)


def test_allocate():
    assert callable(allocate)
    assert isinstance(allocate(100, [1, 1]), list)


def test_convert():
    assert callable(convert)
    assert isinstance(convert(100, Decimal("1.1"), "USD", "EUR"), int)


def test_apply_rules():
    assert callable(apply_rules)
    assert isinstance(apply_rules(1000, [Rule("percent", Decimal("10"))]), tuple)


def test_load_invoices(tmp_path):
    assert callable(load_invoices)
    path = tmp_path / "invoices.csv"
    path.write_text("id,currency,amount\n1,USD,12.34\n", encoding="utf-8")
    assert isinstance(load_invoices(path), list)


def test_prorate():
    assert callable(prorate)
    assert isinstance(
        prorate(
            1000,
            date(2026, 1, 1),
            date(2026, 1, 16),
            date(2026, 1, 1),
            date(2026, 2, 1),
        ),
        int,
    )


def test_invalid_amount_raises():
    with pytest.raises(AmountError):
        parse_amount("not-an-amount")


def test_empty_allocation_raises():
    with pytest.raises(AmountError):
        allocate(100, [])
