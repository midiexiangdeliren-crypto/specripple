# Implementation Plan: Robust CSV Invoice Import

**Branch**: `001-feature` | **Date**: 2026-12-05 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md`

## Summary

Make CSV invoice import robust: strip UTF-8 BOM, accept CRLF/LF, parse per RFC 4180, reject duplicates and wrong-field-count records with 1-based text-editor line numbers via `CsvImportError.line`, and expose a single `import_file(path, out_dir)` entry point that atomically writes one `<id>.json` per record (id, currency, amount in integer minor units).

## Technical Context

**Language/Version**: Python 3.11 (stdlib only, matches existing `src/pricing`)
**Primary Dependencies**: stdlib `csv`, `pathlib`, `json`; existing `src/pricing/model.py` (`Invoice`), `src/pricing/money.py` (`parse_amount`)
**Storage**: Filesystem (source CSV; JSON output files)
**Testing**: pytest (existing `tests/test_importer.py`)
**Target Platform**: Cross-platform (Windows/macOS/Linux), headless CLI/library
**Performance Goals**: N/A (correctness-first; files are operator-scale)
**Constraints**: Line numbers must match a text editor (1-based, counting physical lines, including lines inside quoted fields); output must be all-or-nothing; success replaces prior output atomically
**Scale/Scope**: One module (`src/pricing/importer.py`) + tests; no spec or app-code changes in this planning phase

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The project constitution (`.specify/memory/constitution.md`) is an unratified template with placeholder principles; no enforceable gates are defined.

| Gate | Status |
|------|--------|
| Constitution principles | N/A — template placeholders, no active gates |
| Unresolved clarifications | PASS — all five clarifications recorded in spec.md |
| Post-design re-check | PASS — no new violations introduced |

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (import_file contract)
└── tasks.md             # Phase 2 output (NOT created by $speckit-plan)
```

### Source Code (repository root)

```text
src/pricing/
├── importer.py          # import_file(path, out_dir), CsvImportError, parsing
├── model.py             # Invoice dataclass (existing, unchanged)
└── money.py             # parse_amount (existing, unchanged)

tests/
└── test_importer.py     # unit + failure-mode + atomicity tests
```

**Structure Decision**: Single Python library package; all new behavior lives in `src/pricing/importer.py`. No new subprojects.

## Design Decisions

- **Parsing**: read bytes, decode with `utf-8-sig` (strips BOM), open with `newline=""`, feed `csv.reader` — gives RFC 4180 quoting, CRLF/LF handling, and BOM stripping with stdlib only.
- **Line numbers**: track `reader.line_num`; a record's start line = `line_num` before reading it + 1. With `newline=""`, `line_num` counts physical lines exactly as a text editor, including embedded newlines in quoted fields.
- **Field count check**: compare `len(record)` to header length; mismatch → `CsvImportError(..., line=record_start_line)` naming expected vs actual counts.
- **Duplicate ids**: keep an id → first-line map; on second occurrence raise `CsvImportError` naming the id and the record's start line via `.line`. Entire import rejected (nothing written).
- **Validation-before-write**: all records are parsed and validated in memory before any filesystem mutation; this makes failure atomicity trivial (nothing touched on error).
- **Atomic success write**: build all JSON payloads in memory, write to a staging temp directory next to `out_dir`, then replace `out_dir` contents with staged files (delete stale, move new) so the visible result is the complete new set or the untouched old set.
- **Error channel**: no report file/return value; failures raise `CsvImportError` (existing class already has `.line`), success writes output only.

## Complexity Tracking

No constitution violations; no complexity justifications required.
