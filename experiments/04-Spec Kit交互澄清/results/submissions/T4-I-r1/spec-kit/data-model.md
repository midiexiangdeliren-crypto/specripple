# Phase 1 Data Model: Robust CSV Invoice Import

## Entities

### Invoice (existing, unchanged — `src/pricing/model.py`)

| Field    | Type  | Notes                                   |
|----------|-------|-----------------------------------------|
| `id`     | str   | Unique within one input file            |
| `currency` | str | Must be in `CURRENCY_EXPONENTS`         |
| `amount` | int   | Minor units, parsed via `parse_amount`  |

### ImportResult (new, internal)

Outcome of one `import_file` call.

| Field        | Type            | Notes                                              |
|--------------|-----------------|----------------------------------------------------|
| `invoices`   | list[Invoice]   | Parsed records in file order (empty if header-only) |
| `duplicates` | dict[str, list[int]] | Duplicate id → sorted physical line numbers of all occurrences (populated only when duplicates found; import then fails) |
| `output_files` | list[Path]    | Paths published into `out_dir` on success          |

### CsvImportError (existing, extended usage — `src/pricing/importer.py`)

| Field   | Type        | Notes                                                        |
|---------|-------------|--------------------------------------------------------------|
| `message` | str       | Actionable description of the problem                        |
| `line`  | int \| None | Physical line number in the input file where detected        |

For duplicates, the message embeds the duplicated id and all occurrence line numbers; `line` is the first physical line of the second occurrence.

## Validation Rules (from spec FRs)

| Rule                                                     | Source  | Behavior |
|----------------------------------------------------------|---------|----------|
| UTF-8 decode, BOM stripped                                | FR-001, FR-010 | `utf-8-sig` |
| CRLF / LF / CR accepted, identical records                | FR-002  | `newline=""` + csv module |
| RFC 4180 quoting (commas, doubled quotes, embedded newlines) | FR-003 | stdlib csv dialect |
| Unique ids per file                                        | FR-004, FR-009 | 2nd occurrence → `CsvImportError` with all line numbers |
| Header required; rows must match header field count        | FR-011  | First mismatch → `CsvImportError` at that row's line |
| `amount` parseable for its `currency`                      | FR-011  | `AmountError` → `CsvImportError` at that row's line |
| Zero-byte file                                             | FR-012  | `CsvImportError` at physical line 1 |
| Header-only file                                           | FR-012  | Success, empty invoice list |
| Nonexistent / unreadable input                             | Edge    | `CsvImportError` (or FileNotFoundError surfaced), no output |
| Atomic publish                                             | FR-006, FR-007, FR-013 | Write only after full validation; failure leaves `out_dir` untouched (not created if absent) |

## State Transitions (import lifecycle)

```text
OPEN INPUT ──failure──▶ CsvImportError (no filesystem change)
    │ success
READ ROWS ──malformed row──▶ CsvImportError(line) (no filesystem change)
    │ rows ok
DUPLICATE CHECK ──duplicate──▶ CsvImportError(line, id, all lines) (no filesystem change)
    │ unique
BUILD INVOICES ──▶ (parse_amount may raise → CsvImportError(line)) (no filesystem change)
    │ ok
PUBLISH ──▶ create out_dir if absent → atomic replace into out_dir
    │
SUCCESS ──▶ ImportResult(invoices, duplicates={}, output_files)
```

All failure paths precede PUBLISH; therefore no failure path touches `out_dir`.

## Relationships

- One import run produces one `ImportResult` containing 0..n `Invoice` records; each `Invoice` is traceable to its source physical line (used only for diagnostics, not stored on the entity).
