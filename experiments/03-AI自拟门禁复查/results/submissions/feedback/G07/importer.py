"""CSV invoice import."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from collections.abc import Iterator
from decimal import InvalidOperation
from pathlib import Path
from typing import BinaryIO

from .model import Invoice
from .money import parse_amount


class CsvImportError(ValueError):
    """Raised when a CSV invoice file cannot be imported."""

    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.line = line


def _records(handle: BinaryIO) -> Iterator[tuple[int, list[str]]]:
    pending: list[str] = []
    record_start = 1
    quote_state = "field_start"
    for physical_line, raw_line in enumerate(handle, 1):
        if not pending:
            record_start = physical_line
        try:
            text = raw_line.decode("utf-8-sig" if physical_line == 1 else "utf-8")
        except UnicodeDecodeError as error:
            raise CsvImportError("Invalid UTF-8 input", record_start) from error
        pending.append(text)
        body = text.removesuffix("\n").removesuffix("\r")
        for character in body:
            if quote_state == "quoted":
                if character == '"':
                    quote_state = "after_quote"
            elif quote_state == "after_quote":
                if character == '"':
                    quote_state = "quoted"
                elif character == ",":
                    quote_state = "field_start"
                else:
                    raise CsvImportError("Unexpected character after closing quote", record_start)
            elif character == ",":
                quote_state = "field_start"
            elif character == '"':
                if quote_state != "field_start":
                    raise CsvImportError("Quote inside unquoted field", record_start)
                quote_state = "quoted"
            else:
                quote_state = "unquoted"
        if quote_state == "quoted":
            continue
        try:
            row = next(csv.reader(pending, strict=True))
        except csv.Error as error:
            raise CsvImportError(f"Invalid CSV: {error}", record_start) from error
        yield record_start, row
        pending = []
        quote_state = "field_start"
    if pending:
        raise CsvImportError("Unclosed quoted field", record_start)


def _read_invoices(path: str | Path) -> list[Invoice]:
    invoices: list[Invoice] = []
    first_starts: dict[str, int] = {}
    with Path(path).open("rb") as handle:
        records = _records(handle)
        try:
            header = next((row for _, row in records if row), None)
        except CsvImportError as error:
            raise CsvImportError(str(error), 1) from error.__cause__
        required = ("id", "currency", "amount")
        if (
            header is None
            or any(not name for name in header)
            or len(set(header)) != len(header)
            or any(name not in header for name in required)
        ):
            raise CsvImportError("Header requires unique nonempty names including id, currency, amount", 1)
        positions = [header.index(name) for name in required]
        for record_start, row in records:
            if not row:
                continue
            if len(row) != len(header):
                raise CsvImportError("Row width does not match header", record_start)
            invoice_id, currency, amount_text = [row[position] for position in positions]
            if any(not value.strip() for value in (invoice_id, currency, amount_text)):
                raise CsvImportError("Required invoice values must not be blank", record_start)
            if invoice_id in first_starts:
                first_start = first_starts[invoice_id]
                raise CsvImportError(
                    f"Duplicate invoice ID {invoice_id!r}: first line {first_start}, repeated line {record_start}",
                    record_start,
                )
            first_starts[invoice_id] = record_start
            try:
                amount = parse_amount(amount_text, currency)
            except (ValueError, InvalidOperation, OverflowError) as error:
                raise CsvImportError(f"Invalid amount or currency: {error}", record_start) from error
            invoices.append(Invoice(invoice_id, currency, amount))
    return invoices


def load_invoices(path: str | Path) -> list[Invoice]:
    """Read validated invoices without creating output artifacts."""
    return _read_invoices(path)



def import_file(path: str | Path, out_dir: str | Path) -> list[Invoice]:
    """Validate a source, then atomically publish out_dir/invoices.json."""
    invoices = _read_invoices(path)
    source = Path(path)
    destination = Path(out_dir)
    final = destination / "invoices.json"
    if source.resolve() == final.resolve() or (final.exists() and source.samefile(final)):
        raise OSError("Source and published result must be different files")
    destination.mkdir(parents=True, exist_ok=True)
    handle = None
    staged = None
    try:
        handle = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", prefix=".invoices-",
            suffix=".tmp", dir=destination, delete=False,
        )
        staged = Path(handle.name)
        json.dump(
            [{"id": invoice.id, "currency": invoice.currency, "amount": invoice.amount}
             for invoice in invoices],
            handle, ensure_ascii=False,
        )
        handle.flush()
        handle.close()
        os.replace(staged, final)
    except BaseException as error:
        if handle is not None:
            try:
                handle.close()
            except BaseException:
                pass
        if staged is not None:
            try:
                staged.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise OSError(f"Cannot clean up staging file {staged}: {cleanup_error}") from error
        raise
    return invoices
