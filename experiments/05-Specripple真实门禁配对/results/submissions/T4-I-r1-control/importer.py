"""CSV invoice import."""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from pathlib import Path

from .model import Invoice
from .money import AmountError, format_amount, parse_amount


class CsvImportError(ValueError):
    """Raised when a CSV invoice file cannot be imported."""

    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.line = line


@dataclass
class ImportResult:
    """Outcome of one import_file call."""

    invoices: list[Invoice] = field(default_factory=list)
    duplicates: dict[str, list[int]] = field(default_factory=dict)
    output_files: list[Path] = field(default_factory=list)


def _parse_file(path: Path) -> list[Invoice]:
    """Parse and validate the whole input in memory (no filesystem writes)."""
    try:
        handle = path.open(encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise CsvImportError(f"cannot read input file: {path}") from exc
    with handle:
        reader = csv.reader(handle)
        try:
            header = next(reader, None)
        except csv.Error as exc:
            raise CsvImportError(f"cannot parse CSV: {exc}", line=1) from exc
        if header is None or not any(field.strip() for field in header):
            raise CsvImportError("no header row: file is empty", line=1)
        for required in ("id", "currency", "amount"):
            if required not in header:
                raise CsvImportError(
                    f"missing header column: {required}", line=1
                )
        id_col = header.index("id")
        currency_col = header.index("currency")
        amount_col = header.index("amount")

        invoices: list[Invoice] = []
        seen: dict[str, list[int]] = {}
        line_no = 1  # header row
        for row in reader:
            line_no += 1
            start_line = line_no
            if len(row) != len(header):
                raise CsvImportError(
                    f"row {start_line}: expected {len(header)} fields, "
                    f"got {len(row)}",
                    line=start_line,
                )
            record_id = row[id_col]
            occurrences = seen.setdefault(record_id, [start_line])
            if len(occurrences) > 1:
                lines = ", ".join(str(n) for n in occurrences)
                raise CsvImportError(
                    f"duplicate id '{record_id}' on lines {lines} "
                    f"(line={start_line})",
                    line=start_line,
                )
            try:
                amount = parse_amount(row[amount_col], row[currency_col])
            except AmountError as exc:
                raise CsvImportError(
                    f"row {start_line}: {exc}", line=start_line
                ) from exc
            invoices.append(
                Invoice(
                    id=record_id,
                    currency=row[currency_col],
                    amount=amount,
                )
            )
        return invoices


def _publish(invoices: list[Invoice], out_dir: Path) -> list[Path]:
    """Write output artifacts atomically; only called after full validation."""
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "invoices.csv"
    temp = out_dir / "invoices.csv.tmp"
    try:
        with temp.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["id", "currency", "amount"])
            for invoice in invoices:
                writer.writerow(
                    [invoice.id, invoice.currency,
                     format_amount(invoice.amount, invoice.currency)]
                )
        os.replace(temp, target)
    except BaseException:
        try:
            temp.unlink()
        except OSError:
            pass
        raise
    return [target]


def import_file(path: str | Path, out_dir: str | Path) -> ImportResult:
    """Import invoices from a CSV file and atomically publish the result."""
    invoices = _parse_file(Path(path))
    target_dir = Path(out_dir)
    output_files = _publish(invoices, target_dir)
    return ImportResult(
        invoices=invoices, duplicates={}, output_files=output_files
    )


def load_invoices(path: str | Path) -> list[Invoice]:
    """Read invoices from a CSV file with columns id, currency, amount."""
    invoices: list[Invoice] = []
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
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
