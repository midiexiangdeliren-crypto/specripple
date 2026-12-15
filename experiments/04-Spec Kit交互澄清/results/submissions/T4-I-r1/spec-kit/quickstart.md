# Quickstart: Robust CSV Invoice Import Validation

Prerequisites: Python 3.11+, pytest. All scenarios exercise `import_file(path, out_dir)` from `src/pricing/importer.py` via `tests/test_importer.py`.

## Run the suite

```bash
python -m pytest tests/test_importer.py -v
```

## Validation scenarios

Each scenario: build the input file in a tmp dir, call `import_file`, assert the outcome.

1. **Encodings** — same content saved as UTF-8+BOM+CRLF, UTF-8+CRLF, UTF-8+LF → identical `Invoice` lists; first header field has no BOM; no field ends with `\r`. (US1, SC-001)
2. **Quoting** — file with a quoted field containing commas, doubled quotes (`"say ""hi"""` → `say "hi"`), and an embedded newline → one logical record per row, correct field counts, exact values. (US2, SC-002)
3. **Duplicates** — id repeated on lines 3 and 7 → `CsvImportError` with `line == 7` and a message listing lines 3 and 7; multiple duplicated ids each reported; unique-id file imports cleanly. (US3, SC-003, SC-006)
4. **Atomicity, success** — valid file into an empty `out_dir` → complete output present afterward. (US4)
5. **Atomicity, failure** — file with a malformed row or duplicate id, `out_dir` pre-populated with prior results → error raised, prior results byte-identical, no stray files. Repeat with non-existent `out_dir` → it is still not created. (US4, FR-007, FR-013, SC-004, SC-005)
6. **Edge cases** — zero-byte file → `CsvImportError` at line 1; header-only file → success with zero invoices and valid (empty) output; first malformed row aborts with its line number.

## Expected outcome

All tests pass; every failure assertion checks both the error (message + line number) and that `out_dir` is unchanged/non-created.

References: API contract in [contracts/import_file.md](contracts/import_file.md); entities and validation rules in [data-model.md](data-model.md).
