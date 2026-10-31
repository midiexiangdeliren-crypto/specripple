"""Reference solution for T4 (not shipped to agents)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .model import Invoice
from .money import AmountError, exponent_of, parse_amount


class CsvImportError(ValueError):
    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.line = line


HEADER = ["id", "currency", "amount"]


def _records(handle):
    reader = csv.reader(handle)
    while True:
        start_line = reader.line_num + 1
        try:
            row = next(reader)
        except StopIteration:
            return
        while not row or all(field.strip() == "" for field in row):
            start_line = reader.line_num + 1
            try:
                row = next(reader)
            except StopIteration:
                return
        yield start_line, row


def load_invoices(path: str | Path) -> list[Invoice]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        records = _records(handle)
        try:
            header_line, header = next(records)
        except StopIteration:
            raise CsvImportError("empty file", line=1) from None
        if header != HEADER:
            raise CsvImportError(f"bad header: {header!r}", line=header_line)

        invoices: list[Invoice] = []
        seen: dict[str, int] = {}
        for line, row in records:
            if len(row) != len(HEADER):
                raise CsvImportError(
                    f"expected {len(HEADER)} fields, got {len(row)}", line=line
                )
            invoice_id, currency, amount_text = row
            if invoice_id == "":
                raise CsvImportError("empty id", line=line)
            if invoice_id in seen:
                raise CsvImportError(f"duplicate id: {invoice_id}", line=line)
            try:
                exponent_of(currency)
                amount = parse_amount(amount_text, currency)
            except AmountError as exc:
                raise CsvImportError(str(exc), line=line) from None
            seen[invoice_id] = line
            invoices.append(Invoice(id=invoice_id, currency=currency, amount=amount))
    return invoices


def import_file(path: str | Path, out_dir: str | Path) -> list[Invoice]:
    invoices = load_invoices(path)
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    for invoice in invoices:
        payload = {
            "id": invoice.id,
            "currency": invoice.currency,
            "amount": invoice.amount,
        }
        (target / f"{invoice.id}.json").write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
    return invoices
