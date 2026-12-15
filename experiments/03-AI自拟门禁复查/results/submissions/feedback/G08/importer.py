"""CSV invoice import."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from collections.abc import Iterator
from decimal import DecimalException
from pathlib import Path
from typing import TextIO

from .model import Invoice
from .money import parse_amount


class CsvImportError(ValueError):
    """Raised when a CSV invoice file cannot be imported."""

    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.line = line


def _guard_lines(handle: TextIO) -> Iterator[str]:
    state = "FIELD_START"
    record_start = 1
    for physical_line, text in enumerate(handle, start=1):
        for character in text:
            if state == "QUOTED":
                if character == '"':
                    state = "AFTER_QUOTE"
            elif state == "AFTER_QUOTE" and character == '"':
                state = "QUOTED"
            elif character == ',':
                state = "FIELD_START"
            elif character in '\r\n':
                state = "FIELD_START"
            elif state == "FIELD_START":
                state = "QUOTED" if character == '"' else "UNQUOTED"
            elif state == "AFTER_QUOTE" or character == '"':
                raise CsvImportError(
                    f"Invalid quote placement in record starting on line {record_start}",
                    record_start,
                )
        yield text
        if state != "QUOTED":
            record_start = physical_line + 1
    if state == "QUOTED":
        raise CsvImportError(
            f"Unterminated quoted record starting on line {record_start}", record_start
        )


def _read_invoices(handle: TextIO) -> list[Invoice]:
    reader = csv.reader(
        _guard_lines(handle), delimiter=',', quotechar='"', doublequote=True,
        escapechar=None, skipinitialspace=False, strict=True,
    )
    header = None
    invoices: list[Invoice] = []
    first_seen: dict[str, int] = {}
    required = ("id", "currency", "amount")
    while True:
        start = reader.line_num + 1
        try:
            row = next(reader)
        except StopIteration:
            break
        except csv.Error as error:
            raise CsvImportError(f"Invalid CSV on line {start}: {error}", start) from error
        if not row:
            continue
        if header is None:
            if any(name == "" for name in row) or len(set(row)) != len(row):
                raise CsvImportError(f"Empty or repeated header name on line {start}", start)
            if not set(required).issubset(row):
                raise CsvImportError(f"Missing required header columns on line {start}", start)
            header = row
            indexes = [header.index(name) for name in required]
            continue
        if len(row) != len(header):
            raise CsvImportError(f"Wrong field count on line {start}", start)
        identifier, currency, amount_text = (row[index] for index in indexes)
        if not identifier or not currency or not amount_text:
            raise CsvImportError(f"Empty required field on line {start}", start)
        if identifier in first_seen:
            raise CsvImportError(
                f"Duplicate id {identifier!r}: first seen on line {first_seen[identifier]}, "
                f"repeated on line {start}", start,
            )
        try:
            amount = parse_amount(amount_text, currency)
        except (ValueError, DecimalException, OverflowError) as error:
            raise CsvImportError(f"Invalid money on line {start}: {error}", start) from error
        first_seen[identifier] = start
        invoices.append(Invoice(id=identifier, currency=currency, amount=amount))
    if header is None:
        raise CsvImportError("Missing CSV header")
    return invoices


def load_invoices(path: str | Path) -> list[Invoice]:
    """Read a complete validated list, reporting physical record starting lines."""
    try:
        with Path(path).open(newline="", encoding="utf-8-sig") as handle:
            return _read_invoices(handle)
    except (OSError, UnicodeError) as error:
        raise CsvImportError(f"Cannot open/read source {path}: {error}") from error


def import_file(path: str | Path, out_dir: str | Path) -> Path:
    """Validate the complete source, then atomically publish invoices.json."""
    invoices = load_invoices(path)
    directory = Path(out_dir)
    target = directory / "invoices.json"
    payload = [
        {"id": invoice.id, "currency": invoice.currency, "amount": invoice.amount}
        for invoice in invoices
    ]
    staging: Path | None = None
    operation = "create destination directory"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        operation = "create staging file"
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=directory,
            prefix=".invoices-", suffix=".tmp", delete=False,
        ) as handle:
            staging = Path(handle.name)
            operation = "serialize/write/close staging file"
            json.dump(payload, handle)
        operation = "replace destination"
        os.replace(staging, target)
    except Exception as error:
        if staging is not None:
            try:
                staging.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise CsvImportError(
                    f"Cannot {operation} for {target}: {error}; "
                    f"cleanup failed for {staging}: {cleanup_error}"
                ) from cleanup_error
        if isinstance(error, (OSError, ValueError, TypeError, OverflowError)):
            raise CsvImportError(f"Cannot {operation} for {target}: {error}") from error
        raise
    return target
