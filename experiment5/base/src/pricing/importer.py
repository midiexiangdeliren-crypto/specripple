"""CSV invoice import."""

from __future__ import annotations

import csv
from pathlib import Path

from .model import Invoice
from .money import parse_amount


class CsvImportError(ValueError):
    """Raised when a CSV invoice file cannot be imported."""

    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.line = line


def load_invoices(path: str | Path) -> list[Invoice]:
    """Read invoices from a CSV file with columns id, currency, amount."""
    invoices: list[Invoice] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            invoices.append(
                Invoice(
                    id=row["id"],
                    currency=row["currency"],
                    amount=parse_amount(row["amount"], row["currency"]),
                )
            )
    return invoices
