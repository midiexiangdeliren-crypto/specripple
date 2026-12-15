# Phase 0 Research: Robust CSV Invoice Import

All NEEDS CLARIFICATION items were already resolved in spec.md clarifications (2026-12-05). Remaining unknowns were technical; each resolved below.

## R1: BOM + line-ending handling

- **Decision**: Decode source bytes as UTF-8 with `utf-8-sig` codec; open with `newline=""`.
- **Rationale**: `utf-8-sig` strips a leading BOM when present and is a no-op otherwise; `newline=""` lets `csv` handle CRLF/LF itself, so CR never leaks into field values.
- **Alternatives considered**: manual BOM slice on the first field; normalizing newlines by string replace (breaks embedded newlines in quoted fields).

## R2: RFC 4180 quoting

- **Decision**: Use stdlib `csv.reader` (default dialect: comma, doublequote, embedded newlines allowed).
- **Rationale**: `csv` implements RFC 4180 semantics (quoted commas, `""` escapes, embedded newlines) and preserves embedded newline characters in values.
- **Alternatives considered**: hand-rolled parser (redundant, error-prone); `pandas` (extra dependency, wrong error granularity).

## R3: Text-editor-accurate line numbers

- **Decision**: Track `csv.reader.line_num`; each record's start line = `line_num` value sampled before the record is read, plus 1.
- **Rationale**: With `newline=""`, `line_num` counts every physical line consumed, including lines inside quoted fields — matching a text editor (1-based).
- **Alternatives considered**: counting `\n` in the raw buffer (duplicates the tracking logic); enumerating splitlines (breaks quoted newlines).

## R4: Atomic output semantics

- **Decision**: Validate everything in memory first; on success write payloads to a staging temp directory adjacent to `out_dir`, then swap contents into `out_dir`.
- **Rationale**: Parse-and-validate before any mutation makes "failure leaves out_dir untouched" trivially true; staging + swap makes "success replaces previous result atomically" true without ever exposing a partial set.
- **Alternatives considered**: writing in place and deleting on failure (window of partial state on crash); writing per-file with a journal (over-engineered for operator-scale files).

## R5: Error channel

- **Decision**: Reuse existing `CsvImportError` (`src/pricing/importer.py:12`) which already carries `.line`; raise for duplicates, wrong field count, unreadable file, and non-numeric/unknown-currency amounts (wrapped from `AmountError` with the record's line).
- **Rationale**: Matches FR-010 and the clarification; no new report surface.
- **Alternatives considered**: result object with diagnostics (explicitly rejected by clarification).

## R6: Amount encoding

- **Decision**: Use existing `parse_amount(text, currency)` to produce integer minor units; JSON contains `{"id", "currency", "amount"}` with `amount` as an int.
- **Rationale**: Reuses the project's money rules (currency exponents, ROUND_HALF_UP) without duplication.
- **Alternatives considered**: storing raw decimal strings (violates FR-011's integer-minor-units requirement).
