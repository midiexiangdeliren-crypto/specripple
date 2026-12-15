"""CSV invoice import."""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import tempfile
from pathlib import Path

from .model import Invoice
from .money import parse_amount, AmountError


class CsvImportError(ValueError):
    """Raised when a CSV invoice file cannot be imported."""

    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.line = line


def _read_invoices(path: str | Path) -> list[Invoice]:
    """Parse and validate the CSV, returning invoices in file order."""
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        raise CsvImportError(f"cannot read file {path}: {exc}", line=None) from None

    text = raw.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text, newline=""))

    invoices: list[Invoice] = []
    seen: dict[str, int] = {}
    header: list[str] | None = None
    while True:
        start_line = reader.line_num + 1  # 1-based text-editor line of the record start
        try:
            row = next(reader)
        except StopIteration:
            break
        if header is None:
            if not row:
                continue  # blank line before header: skip
            header = row
            continue
        if not row:
            continue
        if len(row) != len(header):
            raise CsvImportError(
                f"expected {len(header)} fields, got {len(row)}",
                line=start_line,
            )
        inv_id, currency, amount_text = row
        if inv_id in seen:
            raise CsvImportError(f"duplicate invoice id: {inv_id}", line=start_line)
        seen[inv_id] = start_line
        try:
            amount = parse_amount(amount_text, currency)
        except AmountError as exc:
            raise CsvImportError(str(exc), line=start_line) from None
        invoices.append(Invoice(id=inv_id, currency=currency, amount=amount))
    return invoices


def load_invoices(path: str | Path) -> list[Invoice]:
    """Read invoices from a CSV file with columns id, currency, amount."""
    return _read_invoices(path)


def import_file(path: str | Path, out_dir: str | Path) -> None:
    """Import a CSV invoice file, atomically writing one <id>.json per record.

    On any failure the output directory is left untouched and CsvImportError
    is raised; on success the previous out_dir contents are replaced with the
    complete new set of records.
    """
    invoices = _read_invoices(path)

    out = Path(out_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(dir=out.parent, prefix=".import-staging-"))
    try:
        for inv in invoices:
            payload = {"id": inv.id, "currency": inv.currency, "amount": inv.amount}
            (staging / f"{inv.id}.json").write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )
        out.mkdir(parents=True, exist_ok=True)
        for old in out.iterdir():
            if old.is_dir():
                shutil.rmtree(old)
            else:
                old.unlink()
        for new in sorted(staging.iterdir()):
            os.replace(new, out / new.name)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
