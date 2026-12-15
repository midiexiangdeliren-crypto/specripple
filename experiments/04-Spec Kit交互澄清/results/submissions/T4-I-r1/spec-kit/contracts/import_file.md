# Contract: `import_file(path, out_dir)`

Public API of `src/pricing/importer.py` (the only new/changed public surface; `load_invoices` and `CsvImportError` remain as-is).

## Signature

```python
def import_file(path: str | Path, out_dir: str | Path) -> ImportResult
```

## Inputs

- `path`: path to a UTF-8 CSV file (with or without BOM; CRLF/LF/CR line endings). Header row: `id,currency,amount`.
- `out_dir`: target directory for output artifacts.

## Behavior

1. **Parse phase** (no filesystem writes):
   - Open with `encoding="utf-8-sig"`, `newline=""`; parse via stdlib `csv` (RFC 4180).
   - Zero-byte input → `CsvImportError` with `line=1` (no header).
   - First malformed row (wrong field count vs header, unparseable amount, unknown currency) → `CsvImportError` with that row's physical line number. Fail-fast; later rows are not examined.
   - First repeated id → `CsvImportError` with `line` = first physical line of the second occurrence; message lists the duplicated id and the line numbers of **all** its occurrences.
   - Header-only file → valid, empty result.
2. **Publish phase** (only if parse phase fully succeeded):
   - Create `out_dir` if it does not exist (only reached on success).
   - Write output artifacts atomically (temp-then-replace); a successful return guarantees complete, consistent output in `out_dir`.

## Returns

`ImportResult` with `invoices` (list of `Invoice`, file order), `duplicates` (`{}` on success), `output_files` (paths written).

## Raises

`CsvImportError` (subclass of `ValueError`) for every import failure enumerated above; `.line` carries the physical line number where applicable. Nonexistent/unreadable input produces a clear error and no output.

## Failure guarantees

- No partial output ever appears in `out_dir`.
- Pre-existing contents of `out_dir` are never modified or removed by a failed import.
- A failed import does not create `out_dir` if it did not exist.

## Examples (error messages)

```
CsvImportError: duplicate id 'INV-1' on lines 3, 7 (line=7)
CsvImportError: row 4: expected 3 fields, got 2 (line=4)
CsvImportError: no header row: file is empty (line=1)
```
