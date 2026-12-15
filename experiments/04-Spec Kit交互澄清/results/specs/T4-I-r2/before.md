# Feature Specification: Robust CSV Invoice Import

**Feature Branch**: `001-feature`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Make CSV invoice import robust: handle BOM and CRLF, RFC 4180 quoting, duplicate ids with line numbers, and atomic output through a new import_file(path, out_dir)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Import well-formed CSV files reliably (Priority: P1)

A data operator imports an invoice CSV file that was produced by a variety of tools (spreadsheet exporters, Windows editors, partner systems). The import succeeds regardless of byte-order marks or Windows/Unix line endings, and quoted fields (containing commas, quotes, or embedded newlines) are interpreted exactly as RFC 4180 prescribes. Every valid row becomes an output record.

**Why this priority**: This is the core value of the feature — without reliable parsing of real-world files, every other behavior is moot. It delivers a working end-to-end import on its own.

**Independent Test**: Can be fully tested by importing a UTF-8 BOM file with CRLF line endings and RFC 4180-quoted fields, then verifying every row is imported correctly and no characters (e.g., BOM prefix) leak into identifiers or values.

**Acceptance Scenarios**:

1. **Given** a CSV file starting with a UTF-8 BOM, **When** it is imported, **Then** the BOM is stripped and the first row's first field does not contain the BOM prefix.
2. **Given** a CSV file using CRLF line endings, **When** it is imported, **Then** all rows are parsed and no carriage-return characters remain in field values.
3. **Given** a CSV file with LF-only line endings, **When** it is imported, **Then** all rows are parsed successfully.
4. **Given** a CSV file with quoted fields containing commas, escaped quotes, or embedded newlines per RFC 4180, **When** it is imported, **Then** field values are preserved exactly (quote characters removed from the parsed value, embedded content kept intact).

---

### User Story 2 - Duplicate invoice ids are detected and reported with line numbers (Priority: P2)

An operator imports a file that contains two or more rows sharing the same invoice id. The import does not silently drop or silently overwrite rows: the duplicate is detected, and the report identifies each occurrence by its line number in the source file (as seen in a text editor), so the operator can locate and fix the offending rows.

**Why this priority**: Duplicate ids corrupt downstream billing if unnoticed; operators need precise locations to fix data quickly. It builds on successful parsing but is independently testable.

**Independent Test**: Can be fully tested by importing a file with a known duplicate id and verifying the output/report names the invoice id and the line numbers of all its occurrences.

**Acceptance Scenarios**:

1. **Given** a CSV file where an invoice id appears more than once, **When** it is imported, **Then** every occurrence of that id is reported together with its line number in the source file.
2. **Given** a CSV file where an invoice id appears more than once, **When** it is imported, **Then** the disposition of duplicate rows (which rows are output) follows a single, documented, deterministic rule. [NEEDS CLARIFICATION: duplicate handling policy not specified — reject all rows of a duplicated id, keep first occurrence and skip later ones, or keep last occurrence?]
3. **Given** a CSV file with all-unique invoice ids, **When** it is imported, **Then** no duplicate findings are reported.

---

### User Story 3 - Atomic output: all-or-nothing import result (Priority: P3)

An operator imports a file that fails partway (e.g., an unparseable row or a malformed file). No partial or half-written output is produced: the output location contains either the complete result of a successful import or the complete previous state (nothing new), never a partially written set of records.

**Why this priority**: Protects downstream consumers from consuming partial results. The import is still useful (parse + duplicates) without it, so it ranks after the parsing and duplicate stories.

**Independent Test**: Can be fully tested by importing a file that triggers a mid-file failure and verifying that no output files are created or modified, then importing a valid file and verifying complete output.

**Acceptance Scenarios**:

1. **Given** an import that completes successfully, **When** the import finishes, **Then** the complete set of output records is available in the output directory as a single consistent result.
2. **Given** an import that fails at any point (malformed structure, unreadable file), **When** the import fails, **Then** the output directory is left exactly as it was before the import started — no partial records are written.
3. **Given** an import that fails, **When** the failure is reported, **Then** the failure message identifies the problem and, where applicable, the line number in the source file.

---

### Edge Cases

- What happens when the source file does not exist or cannot be read? (Import fails with a clear error; output untouched.)
- What happens when the file is empty or contains only a header row? (Zero records imported; this is treated as a successful, empty import.)
- What happens when a row has fewer or more fields than the header? [NEEDS CLARIFICATION: malformed-row policy not specified — fail the whole import, or skip the row and continue with a report?]
- What happens when a quoted field contains a newline (RFC 4180 allows it)? Line numbers reported for that row and subsequent rows must still match what a text editor shows.
- What happens when the same id is duplicated on the same line context vs. across hundreds of lines? (All occurrences reported; behavior stays deterministic.)
- What happens when the output directory already contains results from a previous import? (Successful import replaces the previous result atomically; failed import leaves it untouched.)

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The import MUST accept a source file path and an output directory through a single import operation (`import_file(path, out_dir)` is the entry point named by the request; the spec treats it as the import operation's contract).
- **FR-002**: The import MUST strip a leading UTF-8 BOM from the file content before parsing so the first field of the first row never includes BOM characters.
- **FR-003**: The import MUST handle both CRLF and LF line endings as row separators, producing identical results for either convention.
- **FR-004**: The import MUST parse fields according to RFC 4180 quoting rules: quoted fields may contain commas, escaped/encoded quote characters, and embedded newlines without breaking row or field boundaries.
- **FR-005**: The import MUST detect duplicate invoice ids within a single imported file and report each duplicate occurrence with its line number in the source file, matching the numbering a text editor displays (1-based, counting every physical line including those inside quoted fields).
- **FR-006**: The import MUST apply one deterministic rule to decide which rows of a duplicated id are written to output. [NEEDS CLARIFICATION: which policy — reject all, keep first, keep last?]
- **FR-007**: The import MUST write output records atomically with respect to the output directory: on success the complete result appears; on any failure the output directory is unchanged (no partial files).
- **FR-008**: The import MUST fail with a clear, actionable error (including line number where applicable) when the file cannot be read or its structure is invalid. [NEEDS CLARIFICATION: whether per-row structural problems (wrong field count) fail the entire import or are skipped with a report]
- **FR-009**: The import MUST treat an empty file or header-only file as a successful import of zero records.
- **FR-010**: The import MUST produce, for every import run, a result summary the operator can inspect: count of records imported, list of duplicates found (id + line numbers), and any rows skipped or errors encountered.

### Key Entities *(include if feature involves data)*

- **Invoice record**: One parsed row of the source CSV; identified by an invoice id (the uniqueness key), plus the row's field values. Every record traces back to a source line number.
- **Import run**: One invocation of the import operation on one source file into one output directory; has an outcome (success/failure), a record count, and a findings list (duplicates with line numbers, skipped rows, errors).
- **Output result**: The complete, consistent set of records produced by a successful import run, placed in the output directory atomically.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of rows in a valid file with BOM, CRLF endings, and RFC 4180 quoted fields are imported with values identical to the original data (no BOM, CR, or stray quote characters in outputs).
- **SC-002**: Every duplicate id in an imported file is reported with 100% of its occurrence line numbers correct as displayed by a text editor.
- **SC-003**: In failure tests (unreadable file, malformed structure, mid-file error), 100% of runs leave the output directory byte-identical to its pre-import state.
- **SC-004**: A first-time operator can diagnose and locate a data problem (duplicate or malformed row) using only the import summary, without opening the file to search manually, in a single pass.
- **SC-005**: Importing the same file twice with no changes produces identical results (deterministic behavior).

## Assumptions

- Source files are UTF-8 text; a UTF-8 BOM may or may not be present.
- The CSV has a header row; the invoice id column is the uniqueness key for duplicate detection.
- Line numbers are 1-based and count physical lines of the source file as shown in a text editor.
- The output directory may contain results of a previous import; a successful run replaces that content as one atomic result, and a failed run leaves it untouched.
- Duplicate handling, malformed-row policy, and the exact report delivery format are the open points marked [NEEDS CLARIFICATION] above; they are deferred to the clarification stage.
