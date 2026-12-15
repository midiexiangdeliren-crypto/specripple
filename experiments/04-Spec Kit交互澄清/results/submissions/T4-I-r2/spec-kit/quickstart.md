# Quickstart: Robust CSV Invoice Import Validation

## Prerequisites

- Python 3.11+, pytest. Working directory: repository root.

## Run existing tests

```bash
python -m pytest tests/test_importer.py -v
```

Expected: all pass, including new BOM/CRLF/RFC 4180, duplicate, field-count, atomicity, and determinism cases.

## Manual validation scenarios

Create a fixture `sample.csv` (UTF-8 **with BOM**, CRLF endings), then run `import_file("sample.csv", out)` from `src.pricing.importer`.

1. **BOM/CRLF/quoted fields** — header `id,currency,amount`; a row with BOM-prefixed first header cell parses to `id` (no `\ufeff`); quoted field `"INV, 1"` and `""` escapes produce clean values; no `\r` remains anywhere.
2. **Duplicate id** — file with `INV-1` on lines 2 and 4 raises `CsvImportError` with `.line == 4`; `out` untouched.
3. **Wrong field count** — record `INV-3,USD` on line 3 raises `CsvImportError` with `.line == 3` and expected-vs-actual counts; `out` untouched.
4. **Atomic success** — put a stale `old.json` in `out`, import a valid file: after the call, `out` contains exactly the new `<id>.json` set and no `old.json`.
5. **Empty / header-only** — import succeeds, `out` ends up empty.
6. **Determinism** — importing the same valid file twice produces identical output.

## References

- Interface details: [contracts/import_file.md](./contracts/import_file.md)
- Entities and validation rules: [data-model.md](./data-model.md)
- Design rationale: [research.md](./research.md)
