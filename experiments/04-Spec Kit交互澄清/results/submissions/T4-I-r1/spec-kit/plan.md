# Implementation Plan: Robust CSV Invoice Import

**Branch**: `001-robust-csv-invoice-import` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md`

## Summary

Harden CSV invoice import in `src/pricing/importer.py`: parse UTF-8 (with/without BOM) with CRLF/LF/CR line endings, RFC 4180 quoting via the stdlib `csv` module, fail-fast validation (malformed rows, duplicate ids with all occurrence line numbers), and a new public `import_file(path, out_dir)` that publishes output atomically — on any failure `out_dir` is left exactly as it was (not created if absent, prior results untouched).

## Technical Context

**Language/Version**: Python 3.11+ (matches existing `src/pricing` code using `X | Y` unions)
**Primary Dependencies**: stdlib only (`csv`, `pathlib`, `tempfile`, `decimal` via `money.py`)
**Storage**: Filesystem (input CSV, output directory)
**Testing**: pytest (`tests/`, e.g. existing `tests/test_importer.py`)
**Target Platform**: Cross-platform CLI/library (Windows + Unix)
**Project Type**: Library with test suite
**Performance Goals**: Not prescribed; typical invoice-file sizes (thousands of rows)
**Constraints**: Atomic output; fail-fast on first malformed record; errors cite physical line numbers
**Scale/Scope**: Single module (`src/pricing/importer.py`) + tests

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution file is the unfilled template (no ratified principles/gates). No gate violations apply. Design keeps to the stdlib, existing module conventions, and test-first validation via `tests/test_importer.py` — consistent with template defaults.

**Verdict**: PASS (pre- and post-design; no violations to justify in Complexity Tracking).

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── import_file.md   # Public API contract for import_file
└── tasks.md             # Phase 2 output ($speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
src/pricing/
├── importer.py          # Modified: robust parsing + import_file(path, out_dir)
├── model.py             # Invoice dataclass (unchanged)
└── money.py             # parse_amount/format_amount (unchanged)

tests/
└── test_importer.py     # Extended: encoding, quoting, duplicates, atomicity, errors
```

**Structure Decision**: Single project; all changes confined to `src/pricing/importer.py` with tests in `tests/test_importer.py`. No new packages.

## Complexity Tracking

No violations.
