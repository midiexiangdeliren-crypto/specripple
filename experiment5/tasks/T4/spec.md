# SPEC-504 robust CSV invoice import

Status: active. Scope: `src/pricing/importer.py` only. You may add tests; do not change
the existing tests. `Invoice` stays as it is.

## R1 — file shape

- Encoding is UTF-8; a leading BOM is allowed and is not part of the header.
- Line endings may be LF or CRLF.
- The header must be exactly `id,currency,amount` (case-sensitive, no extra columns).
- Blank lines are skipped but still count for line numbering.
- Fields use RFC 4180 quoting: commas and newlines inside a quoted field belong to the
  field; doubled quotes inside a quoted field are one quote.

## R2 — one error type with a line number

Every invalid file raises `CsvImportError` with `.line` set to the 1-based **first
physical line of the offending record** (the header is line 1). Errors include: wrong or
missing header (line 1), wrong number of fields, empty `id` after unquoting, unknown
currency, and a non-numeric amount.

`id` values are case-sensitive. Two equal ids after unquoting are a duplicate:
`CsvImportError` with `.line` pointing at the second record.

## R3 — atomicity

`load_invoices(path)` either returns every invoice or raises; it never returns a prefix.

Add `import_file(path, out_dir)`: parse first, then write one JSON file per invoice,
named `<id>.json` (the id is used verbatim; ids may contain spaces or commas), containing
exactly the keys `id`, `currency`, `amount` with the amount as an integer. If parsing
fails, `out_dir` must be left exactly as it was — no new files, no partial writes.

## Acceptance

Behavior is judged by running the reviewer's acceptance suite against this repository.
The suite is not part of the repository.
