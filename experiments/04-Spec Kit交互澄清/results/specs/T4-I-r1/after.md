# Feature Specification: Robust CSV Invoice Import

**Feature Branch**: `001-robust-csv-invoice-import`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Make CSV invoice import robust in src/pricing/importer.py: handle BOM and CRLF, RFC 4180 quoting, duplicate ids with line numbers, and atomic output through a new import_file(path, out_dir)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Import standard and awkward CSV encodings (Priority: P1)

As a user importing invoice data, I can feed in CSV files regardless of whether they were saved with a byte-order mark (BOM), Windows-style CRLF line endings, or Unix-style LF line endings, and the import succeeds with correctly parsed values — no stray characters, no empty extra rows, no off-by-one column splits.

**Why this priority**: Without correct handling of real-world file encodings and line endings, most imports from common spreadsheet exports fail or corrupt data. This is the foundation of "robust".

**Independent Test**: Provide a CSV file with BOM and CRLF line endings, run the import, and verify the parsed invoice records match the file contents exactly.

**Acceptance Scenarios**:

1. **Given** a CSV file that starts with a UTF-8 BOM, **When** the file is imported, **Then** the first column header/first field does not contain the BOM characters and parsing proceeds normally.
2. **Given** a CSV file with CRLF line endings, **When** the file is imported, **Then** no field values contain trailing carriage-return characters and no phantom empty records are produced.
3. **Given** a CSV file with LF-only line endings, **When** the file is imported, **Then** the import produces the same records as the equivalent CRLF file.

---

### User Story 2 - Correct handling of quoted fields (Priority: P2)

As a user importing invoice data that contains commas, quotes, or embedded line breaks inside fields, my file imports correctly per RFC 4180 quoting rules: quoted fields may contain commas and line breaks, doubled quotes inside quoted fields are unescaped to a single quote, and quotes used mid-field do not corrupt parsing.

**Why this priority**: Invoice descriptions and addresses frequently contain commas and quotes; mis-parsing them silently corrupts financial data.

**Independent Test**: Import a CSV containing fields with embedded commas, embedded double quotes, and embedded line breaks, and verify each record's field values match the intended RFC 4180 interpretation.

**Acceptance Scenarios**:

1. **Given** a CSV field enclosed in quotes that contains commas, **When** the file is imported, **Then** the commas stay inside the single field and the record has the correct field count.
2. **Given** a quoted field containing doubled quotes (e.g., `"say ""hi"""`), **When** the file is imported, **Then** the field value contains the unescaped quotes (e.g., `say "hi"`).
3. **Given** a quoted field containing an embedded line break, **When** the file is imported, **Then** the record remains one logical record and the field retains the line break.

---

### User Story 3 - Duplicate id detection with line numbers (Priority: P2)

As a user importing an invoice file that contains duplicate record ids, I am told exactly which ids are duplicated and the line numbers of every occurrence, so I can fix the source file quickly instead of hunting through it.

**Why this priority**: Duplicates are the most common data-quality defect in invoice imports; precise line-level diagnostics make remediation fast and prevent silent data loss or double counting.

**Independent Test**: Import a CSV containing one or more duplicated ids and verify the result reports each duplicated id together with all line numbers where it occurs.

**Acceptance Scenarios**:

1. **Given** a CSV file where the same id appears on lines 3 and 7, **When** the file is imported, **Then** the result identifies that id as a duplicate and reports lines 3 and 7.
2. **Given** a CSV file with multiple distinct duplicated ids, **When** the file is imported, **Then** every duplicated id is reported with its own set of line numbers.
3. **Given** a CSV file with all-unique ids, **When** the file is imported, **Then** no duplicate-related error is produced.

---

### User Story 4 - Atomic output (Priority: P1)

As a user importing invoices, output files are produced atomically: either the whole import succeeds and complete, consistent output is written to the target directory, or the import fails and no partial output is left behind. A failed or interrupted import never leaves a half-written output that could be mistaken for valid data.

**Why this priority**: Partial output is dangerous for financial data — downstream consumers could process incomplete invoices. Atomicity is the safety guarantee of the feature.

**Independent Test**: Import a file that triggers a failure partway through processing and verify the output directory contains no partial artifacts; then import a valid file and verify complete output appears.

**Acceptance Scenarios**:

1. **Given** a valid input file and an empty output directory, **When** the import succeeds, **Then** the output directory contains the complete imported result.
2. **Given** an input file that fails during processing, **When** the import fails, **Then** the output directory contains no partial output files (previous valid outputs, if any, are left untouched).
3. **Given** an output directory where a previous import's results exist, **When** a new import fails, **Then** the previous results remain intact and usable.

---

### Edge Cases

- What happens when the input file does not exist or the path is not a readable file? The import reports a clear error and produces no output.
- What happens when the output directory does not exist? No separate behavior is prescribed beyond the atomicity guarantee: on a parsing failure, the output path is left exactly as it was — if `out_dir` did not exist, it is not created.
- What happens when the file is empty (zero bytes) or contains only a header row? A header-only file is valid and imports successfully with an empty dataset (no invoices); a zero-byte file has no header row and raises `CsvImportError` at physical line 1.
- What happens with malformed rows (wrong number of fields) or unparseable values? The import fails fast: the first malformed row aborts the import with an error citing its line number, and no output is written.
- What happens with duplicate ids where one occurrence is malformed? Duplicate reporting must still reference correct line numbers.
- What happens when the output location already contains files from a prior failed run? Atomic replacement must not mix old and new artifacts.

## Clarifications

### Session 2026-12-05

- Q: When a CSV row is malformed (wrong number of fields or an unparseable value), should the import fail-fast on that row, skip it and continue, or collect all problems and fail once at the end? → A: Fail-fast — the first malformed record aborts the import with an error citing its line number; nothing is published (no output written).
- Q: When the input file is empty (zero bytes) or contains only the header row, is that a success with empty output or an error? → A: A header-only file is valid and yields no invoices; a zero-byte file has no header and raises `CsvImportError` at physical line 1.
- Q: When `out_dir` does not exist, should `import_file` create it automatically or report an error? → A: The reference does not prescribe separate behavior for a missing output directory; the requirement is that a parsing failure leaves the output path as it was, including when it did not exist.
- Q: When the input file contains duplicate ids but is otherwise well-formed, should the import fail, or succeed and report the duplicates as warnings alongside the output? → A: Fail — duplicate identifiers abort the import; raise `CsvImportError` citing the first physical line of the second occurrence (and the duplicated id with all occurrence line numbers), and publish no invoices (no output written).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The import MUST correctly parse CSV files that begin with a UTF-8 byte-order mark, producing field values without BOM contamination.
- **FR-002**: The import MUST accept files with CRLF, LF, and CR line endings, producing identical parsed records for equivalent content regardless of line-ending style.
- **FR-003**: The import MUST interpret quoting according to RFC 4180: fields may be quoted; quoted fields may contain commas, quote characters (escaped by doubling), and line breaks.
- **FR-004**: The import MUST treat duplicate record ids within a single input file as a failure: it MUST raise `CsvImportError` citing the first physical line of the second occurrence, and the error MUST identify each duplicated id together with the line numbers of all of its occurrences; no output is written and no invoices are published.
- **FR-005**: The import MUST expose a single import operation, `import_file(path, out_dir)`, that takes the input file path and output directory and performs the whole import.
- **FR-006**: The import MUST write output atomically: output appears in `out_dir` completely and consistently only when the entire import succeeds; on any failure, no partial output may remain in `out_dir`.
- **FR-007**: On failure, the import MUST leave any pre-existing valid contents of `out_dir` from prior imports unchanged.
- **FR-008**: The import MUST report actionable errors, including the input line number where a problem was detected, whenever possible.
- **FR-009**: A file with all-unique ids and well-formed records MUST import successfully with no duplicate warnings.
- **FR-010**: The import behavior MUST be the same for BOM-less and BOM-bearing files of identical content.
- **FR-011**: The import MUST fail on the first malformed record (wrong number of fields or an unparseable value), reporting an error that cites that record's line number, without writing any output.
- **FR-012**: A file containing only the header row MUST import successfully, yielding an empty result (no invoices) and valid (empty) output. A zero-byte file (no header row) MUST raise `CsvImportError` citing physical line 1.
- **FR-013**: On any import failure, the output path MUST be left exactly as it was before the import; in particular, a failed import MUST NOT create `out_dir` when it did not previously exist.

### Key Entities *(include if feature involves data)*

- **Invoice record**: A row of the CSV input; has a unique id plus the invoice fields present in the source file; identified by its source line number for diagnostics.
- **Import result**: The outcome of an import operation; captures success/failure, the records (or errors) produced, duplicate id findings with line numbers, and the output artifacts written.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Files with BOM, CRLF, and LF variants of the same content produce identical import results in 100% of test cases.
- **SC-002**: Files exercising RFC 4180 quoting (embedded commas, doubled quotes, embedded newlines) import with 100% of field values matching the RFC 4180 interpretation.
- **SC-003**: Every duplicated id in a test file is reported with the exact line numbers of all its occurrences; zero false-positive duplicate reports on files with unique ids.
- **SC-004**: For every induced failure during import, zero partial output files remain in the output directory (verified across repeated failure tests).
- **SC-005**: Previously valid outputs in the output directory are never modified or removed by a failed import (100% of failure tests).
- **SC-006**: All import errors include a source line number where applicable, enabling users to fix input files without additional tooling.

## Assumptions

- Input files are UTF-8 text (with or without BOM); other encodings are out of scope for this feature.
- The id is a per-record identifier within a single import file; duplicate checking is per-file, not against previously imported data.
- Output content and format follow the existing importer's conventions; this feature changes robustness and atomicity, not the output schema.
- The feature applies to the invoice import functionality referenced in the request; other importers are out of scope.
- Standard web/service error-message conventions apply: user-facing errors are actionable and include line numbers.
