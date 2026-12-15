# Data Model: Robust CSV Invoice Import

## Entities

### Invoice record

One parsed CSV row (after the header).

| Field | Type | Source | Rules |
|-------|------|--------|-------|
| `id` | str | column `id` (RFC 4180-decoded, BOM-free) | Uniqueness key within one file; used verbatim in output filename `<id>.json`; must be filename-representable (out-of-scope otherwise) |
| `currency` | str | column `currency` | Must be a key of `CURRENCY_EXPONENTS` (USD, EUR, JPY, KWD); else `AmountError` → `CsvImportError` |
| `amount` | int | column `amount` via `parse_amount` | Integer minor units per currency exponent (USD/EUR ×100, JPY ×1, KWD ×1000); ROUND_HALF_UP |

Derived per record: `line` — 1-based physical start line of the record in the source file (for error reporting only).

### Import run

One call to `import_file(path, out_dir)`.

State: `parsing → validating → writing → success` or `→ failed (CsvImportError raised)`.

- **parsing/validating**: pure in-memory; no filesystem effect.
- **writing**: staging temp dir populated, then swapped into `out_dir`.
- **failed**: `out_dir` byte-identical to pre-call state.

### Output result

Set of `<id>.json` files in `out_dir`, one per record:

```json
{"id": "INV-1", "currency": "USD", "amount": 1050}
```

Exactly three keys; `amount` is a JSON integer in minor units. A successful run replaces the previous directory contents as one set; a failed run changes nothing.

## Validation rules (from requirements)

| Rule | Trigger | Effect |
|------|---------|--------|
| Empty / header-only file | zero data records | Success, zero output files (FR-009) |
| Field count ≠ header count | any record | `CsvImportError("expected N fields, got M", line=record start line)`; no output (FR-008) |
| Duplicate id | id seen before | `CsvImportError("duplicate invoice id: <id>", line=second-or-later occurrence start line)`; no output (FR-006) |
| Unreadable file | IO error | `CsvImportError` without `.line`; no output |
| Bad amount / currency | `AmountError` | `CsvImportError(..., line=record start line)`; no output |

## Line-number semantics

1-based, counting every physical line as a text editor does, including lines inside quoted fields. A record's line is the line where its first field begins. Quoted-newline records therefore do not shift later records' numbers.
