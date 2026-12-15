# Phase 0 Research: Robust CSV Invoice Import

## R1: BOM handling

**Decision**: Open input with `encoding="utf-8-sig"`.
**Rationale**: `utf-8-sig` decodes BOM-less files identically and strips a leading UTF-8 BOM, satisfying FR-001/FR-010 with one change. Python's csv module operates on decoded text.
**Alternatives considered**: Manually sniffing/stripping `\ufeff` from the first header field — redundant and error-prone; decoding bytes as `utf-8` then fixing the header — fragile with `DictReader`.

## R2: Line endings (CRLF/LF/CR)

**Decision**: Open with `newline=""` (as the current code does) and rely on the stdlib `csv` reader, which handles CRLF/LF/CR per RFC 4180; read the file as text lines to compute physical line numbers for diagnostics.
**Rationale**: `newline=""` is the documented requirement for the `csv` module; it disables universal-newline translation so the reader sees raw line terminators and no phantom empty rows or trailing `\r` appear (FR-002). Physical line counting for error messages uses the raw text stream.
**Alternatives considered**: Universal newlines (`newline=None`) — can corrupt quoted fields containing embedded newlines; manual line splitting — reimplements the csv module.

## R3: RFC 4180 quoting

**Decision**: Use the stdlib `csv.reader`/`csv.DictReader` with default dialect (`excel`, `QUOTE_MINIMAL`, `doublequote=True`).
**Rationale**: The stdlib csv module implements RFC 4180 semantics: quoted fields may contain commas, doubled quotes are unescaped, and embedded line breaks stay within one logical record (FR-003, SC-002).
**Alternatives considered**: Hand-rolled parser — unnecessary duplication of well-tested stdlib behavior; third-party libraries — no dependency is justified.

## R4: Duplicate detection & fail-fast semantics

**Decision**: While reading, maintain `id → [line numbers]`. On the second occurrence of any id, or on the first malformed row (wrong field count / unparseable amount / unknown currency), abort immediately and raise `CsvImportError` before any output is written.
**Rationale**: Matches clarified spec decisions: fail-fast on first malformed record; duplicates abort the import citing the first physical line of the second occurrence plus all occurrence line numbers (FR-004, FR-011, SC-003, SC-006). Physical line numbers must account for records spanning multiple text lines (quoted newlines) — track the reader's own line count (`reader.line_num`) rather than a naive row counter.
**Alternatives considered**: Collect-all-then-report — rejected by clarification; warnings on duplicates — rejected by clarification.

## R5: Atomic output

**Decision**: Parse and validate fully in memory first. Only after the entire file is accepted, write output files to a temporary directory (or temp file within `out_dir`'s parent), then atomically publish into `out_dir` via `os.replace`. If `out_dir` does not exist, create it only at publish time, after validation succeeds. On any failure before publish, no filesystem changes are made.
**Rationale**: Parse-then-publish guarantees FR-006/FR-007/FR-013: a failed import never writes partial output, never modifies prior results, and never creates a missing `out_dir` (a clarification explicitly requires this). Since the dataset fits in memory (invoice-file scale), two-phase (validate fully, then publish) is simpler and strictly safer than streaming into a temp dir.
**Alternatives considered**: Stream rows to a temp dir during parsing then rename — needed only for datasets too large for memory, which is out of scope; write temp files directly in `out_dir` — would risk leaving stray temp artifacts visible in the output directory.

## R6: Empty / header-only files

**Decision**: Zero-byte file → `CsvImportError` at physical line 1 ("no header row"). Header-only file → success with empty invoice list; publish empty/valid output per the importer's output conventions.
**Rationale**: Directly restates clarified decision and FR-012.

## R7: Output format

**Decision**: Preserve the existing importer's output conventions; this feature changes robustness and atomicity only (spec assumption). Output content is derived from the parsed `Invoice` records (id, currency, amount in minor units via `money.format_amount`).
**Rationale**: Spec Assumption: "Output content and format follow the existing importer's conventions."
**Alternatives considered**: New output schema — explicitly out of scope.
