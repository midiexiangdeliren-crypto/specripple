# Contract: `import_file(path, out_dir)`

Public interface of `src/pricing/importer.py`. This is the sole operator-facing surface of the feature.

## Signature

```python
def import_file(path: str | Path, out_dir: str | Path) -> None
```

## Inputs

- `path`: filesystem path to a UTF-8 CSV file (optional UTF-8 BOM; CRLF or LF endings). Header row: `id,currency,amount`.
- `out_dir`: directory that receives the output result. May contain a previous import's result.

## Behavior

1. Decode with BOM stripping (`utf-8-sig`); parse per RFC 4180 (quoted commas, `""` escapes, embedded newlines); CRLF and LF both accepted with identical results.
2. Parse each data record into an `Invoice` (id, currency, amount = integer minor units via `parse_amount`).
3. Track each record's physical start line (1-based, text-editor numbering, counting lines inside quoted fields).
4. On any failure condition below, raise `CsvImportError` **before touching the filesystem output**: `.line` holds the offending record's start line (None for unreadable-file errors). No report file, no return value.
5. On success, replace the entire contents of `out_dir` with one JSON file per record, named `<id>.json` (id verbatim; ids with spaces/commas in scope), each containing exactly `{"id": str, "currency": str, "amount": int}`.

## Error contract

| Condition | `CsvImportError.message` | `.line` |
|-----------|--------------------------|---------|
| Duplicate id | names the duplicated id | second (or later) occurrence's record start line |
| Field count mismatch | expected vs actual count | offending record's first physical line |
| Unreadable/nonexistent file | names the problem | `None` |
| Invalid amount or unknown currency | names the problem | offending record's start line |

Invalid input ⇒ no output files are written; existing `out_dir` content is untouched.

## Success contract

- Empty file or header-only file ⇒ success with zero `<id>.json` files (previous contents replaced/cleared).
- Deterministic: importing the same file twice yields identical output.
- Output is all-or-nothing: the complete new set appears atomically; never a partial set.

## Example

Input `invoices.csv` (UTF-8 BOM, CRLF):

```
id,currency,amount
"INV, 1",USD,10.50
INV-2,JPY,"1000"
```

`import_file("invoices.csv", out)` writes:

- `out/INV, 1.json` → `{"id": "INV, 1", "currency": "USD", "amount": 1050}`
- `out/INV-2.json` → `{"id": "INV-2", "currency": "JPY", "amount": 1000}`
