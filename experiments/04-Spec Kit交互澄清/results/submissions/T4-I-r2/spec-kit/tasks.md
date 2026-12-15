# Tasks: Robust CSV Invoice Import

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Tests are explicitly requested (plan.md: pytest in `tests/test_importer.py`). Test tasks are included and MUST be written to FAIL before their implementation tasks.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root
- All new behavior lives in `src/pricing/importer.py`; tests in `tests/test_importer.py` (per plan.md Structure Decision)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm existing scaffolding is ready; no new projects needed

- [X] T001 Verify existing package scaffolding in `src/pricing/` (`__init__.py`, `model.py` with `Invoice`, `money.py` with `parse_amount`) and pytest runner in `tests/test_importer.py` execute via `python -m pytest tests/test_importer.py`; do not modify spec or existing app code
- [X] T002 [P] Confirm `CsvImportError` in `src/pricing/importer.py` already carries the `.line` attribute per spec.md FR-010 clarification; record any gap for T006

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core parsing/line-tracking infrastructure that ALL user stories depend on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Write failing tests in `tests/test_importer.py` for base parsing infrastructure: a UTF-8 BOM + CRLF fixture with header `id,currency,amount` parses into records with BOM-free ids and CR-free values (asserts `import_file` success path; expect failure/import error until T005–T006 land)
- [X] T004 [P] Write failing test in `tests/test_importer.py` for line-number semantics: a fixture with a quoted field containing an embedded newline; assert the record start line (1-based text-editor numbering, per data-model.md "Line-number semantics") matches what a text editor shows for that record and the following record
- [X] T005 Implement core record reading in `src/pricing/importer.py`: read bytes and decode with `utf-8-sig` (BOM strip, FR-002), open with `newline=""`, feed `csv.reader` for RFC 4180 quoting (FR-004) and CRLF/LF handling (FR-003); track `reader.line_num` so each record's start line = `line_num` before reading + 1 (per plan.md Design Decisions)
- [X] T006 Implement `import_file(path, out_dir)` public entry point in `src/pricing/importer.py` per `contracts/import_file.md` signature: header row `id,currency,amount`; per-record conversion to `Invoice` via `parse_amount` (`data-model.md` Invoice record: `currency` must be a key of `CURRENCY_EXPONENTS`, `amount` integer minor units); raise `CsvImportError(..., line=record start line)` on `AmountError` (data-model.md validation rule "Bad amount / currency"); empty/header-only file succeeds with zero records (FR-009); write path deferred to US3 (may raise NotImplementedError for now, tests limited to parse/validate behavior)

**Checkpoint**: Parsing + line tracking ready; US1 tests (except output write) can pass

---

## Phase 3: User Story 1 — Import well-formed CSV files reliably (Priority: P1) 🎯 MVP

**Goal**: BOM/CRLF/RFC 4180 files parse exactly; every valid row imports end-to-end

**Independent Test**: Import a UTF-8 BOM file with CRLF endings and RFC 4180-quoted fields; verify every row imports correctly and no BOM/CR/stray quotes leak into values (spec.md US1 Independent Test)

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T007 [P] [US1] Add test in `tests/test_importer.py`: BOM scenario (spec US1-1) — file starting with UTF-8 BOM imports; first field of first row contains no BOM prefix
- [X] T008 [P] [US1] Add test in `tests/test_importer.py`: CRLF and LF-only scenarios (spec US1-2, US1-3) — identical records parsed for either convention, no `\r` in values
- [X] T009 [P] [US1] Add test in `tests/test_importer.py`: RFC 4180 quoting scenario (spec US1-4) — quoted fields with commas, `""` escaped quotes, embedded newlines preserved exactly; quote chars removed from parsed values
- [X] T010 [P] [US1] Add end-to-end test in `tests/test_importer.py` per `contracts/import_file.md` Example: BOM+CRLF input with `"INV, 1",USD,10.50` and `INV-2,JPY,"1000"` produces `out/INV, 1.json` = `{"id": "INV, 1", "currency": "USD", "amount": 1050}` and `out/INV-2.json` = `{"id": "INV-2", "currency": "JPY", "amount": 1000}` (FR-011 output artifact; skip if US3 write not yet implemented — move execution after Phase 5, keep test written here)

### Implementation for User Story 1

- [X] T011 [US1] Verify/complete BOM, newline, and quoting behavior in `src/pricing/importer.py` against T007–T009 (adjust `encoding="utf-8-sig"` + `newline=""` usage from T005 if any scenario fails; cite `data-model.md` Invoice record `id` rule: RFC 4180-decoded, BOM-free)
- [X] T012 [US1] Run `python -m pytest tests/test_importer.py -k "US1 or bom or crlf or quoting"` and confirm US1 scenarios pass; SC-001 spot check (no BOM/CR/stray quotes in outputs)

**Checkpoint**: User Story 1 fully functional and independently testable

---

## Phase 4: User Story 2 — Duplicate invoice ids rejected with line numbers (Priority: P2)

**Goal**: Duplicate ids reject the entire import; `CsvImportError.line` names the second occurrence's physical start line

**Independent Test**: Import a file with a known duplicate id; verify rejection (no output) and the raised error names the id and the second occurrence's line (spec.md US2, clarifications Q1)

### Tests for User Story 2 ⚠️

- [X] T013 [P] [US2] Add test in `tests/test_importer.py`: duplicate id scenario (spec US2-1/US2-2) — `CsvImportError` raised, message names the duplicated id, `.line` equals the second occurrence's physical record start line, and no output files are written
- [X] T014 [P] [US2] Add test in `tests/test_importer.py`: all-unique ids produce no error (spec US2-3), and duplicates spanning hundreds of lines / across quoted-newline records report the correct text-editor line number (spec Edge Cases; FR-005 1-based physical-line numbering)
- [X] T015 [P] [US2] Add test in `tests/test_importer.py`: field-count mismatch scenario (spec clarification Q2, FR-008) — record with fewer/more fields than header raises `CsvImportError` naming expected vs actual count with `.line` = record's first physical line, no output

### Implementation for User Story 2

- [X] T016 [US2] Implement duplicate detection in `src/pricing/importer.py`: id → first-line map; on a repeated id raise `CsvImportError("duplicate invoice id: <id>", line=<occurrence start line>)` before any filesystem output (FR-006; `data-model.md` Invoice record `id` rule: uniqueness key within one file)
- [X] T017 [US2] Implement field-count validation in `src/pricing/importer.py`: compare `len(record)` to header length; mismatch → `CsvImportError("expected N fields, got M", line=record_start_line)` (FR-008; plan.md Design Decisions)
- [X] T018 [US2] Run `python -m pytest tests/test_importer.py -k "duplicate or field_count"` and confirm US2 scenarios pass with correct `.line` values (SC-002 spot check)

**Checkpoint**: User Stories 1 AND 2 work independently

---

## Phase 5: User Story 3 — Atomic output: all-or-nothing import (Priority: P3)

**Goal**: `out_dir` receives the complete `<id>.json` set on success, is byte-identical to pre-call state on any failure

**Independent Test**: Import a file that triggers a mid-file failure and verify no output files are created/modified; then import a valid file and verify complete output (spec.md US3 Independent Test)

### Tests for User Story 3 ⚠️

- [X] T019 [P] [US3] Add test in `tests/test_importer.py`: success writes one JSON file per record named `<id>.json` (id verbatim, ids with spaces/commas in scope), each containing exactly `{"id", "currency", "amount"}` with integer minor-unit `amount` (FR-011; `data-model.md` Output result example)
- [X] T020 [P] [US3] Add test in `tests/test_importer.py`: failure leaves `out_dir` untouched — pre-seed `out_dir` with prior results, run an import failing on duplicate / field-count / bad amount / unreadable file, assert directory byte-identical (SC-003; `data-model.md` Import run "failed" state)
- [X] T021 [P] [US3] Add test in `tests/test_importer.py`: success replaces previous `out_dir` contents as one atomic set (stale files cleared), and re-importing the same file yields identical output (SC-005; `contracts/import_file.md` Success contract)
- [X] T022 [P] [US3] Add test in `tests/test_importer.py`: unreadable/nonexistent file raises `CsvImportError` with `.line is None` (`contracts/import_file.md` Error contract row "Unreadable/nonexistent file")

### Implementation for User Story 3

- [X] T023 [US3] Implement validation-before-write ordering in `src/pricing/importer.py`: all records parsed and validated in memory before any filesystem mutation (plan.md Design Decisions; guarantees failure atomicity trivially)
- [X] T024 [US3] Implement atomic success write in `src/pricing/importer.py`: build all JSON payloads in memory, write to a staging temp dir next to `out_dir`, then swap staged files into `out_dir` (delete stale, move new) so the result is the complete new set or untouched old set (plan.md Design Decisions; FR-007)
- [X] T025 [US3] Implement unreadable-file handling in `src/pricing/importer.py`: wrap IO errors as `CsvImportError` naming the problem with `line=None`, before touching output (`contracts/import_file.md` Error contract)
- [X] T026 [US3] Run `python -m pytest tests/test_importer.py` (full suite) and confirm US3 tests plus T010 end-to-end test pass; SC-003/SC-005 spot checks

**Checkpoint**: All user stories independently functional; full pytest suite green

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Cross-story validation and determinism confirmation

- [X] T027 Run `quickstart.md` scenarios end-to-end against `src/pricing/importer.py` and reconcile any divergence with the contract in `contracts/import_file.md`
- [X] T028 Run the complete suite `python -m pytest tests/` and confirm no regressions in `tests/test_money.py`, `tests/test_discounts.py`, `tests/test_proration.py`, `tests/test_importer.py`; verify determinism by importing the same fixture twice and diffing `out_dir` (SC-005)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Foundational; T010's execution waits for Phase 5 write implementation
- **US2 (Phase 4)**: Depends on Foundational; independent of US1's implementation but reuses its parser
- **US3 (Phase 5)**: Depends on Foundational; T026 runs the full suite so it follows US1+US2 in practice
- **Polish (Phase 6)**: Depends on all user stories complete

### User Story Dependencies

- **US1 (P1)**: After Phase 2 — no dependency on other stories
- **US2 (P2)**: After Phase 2 — independently testable; builds on US1's parsing
- **US3 (P3)**: After Phase 2 — atomic write depends on the validated record set from US1/US2 logic

### Within Each User Story

- Tests written and FAILING before implementation
- Parsing/validation before write logic
- Story complete before next priority

### Parallel Opportunities

- T002, T004 (Phase 1–2 tests) can run in parallel
- T007–T010 (US1 tests), T013–T015 (US2 tests), T019–T022 (US3 tests) are all [P] — different test cases in the same file may be authored together but are grouped per story
- Implementation within a story is sequential (same file `src/pricing/importer.py`); different stories must NOT be implemented in parallel on the same file

---

## Parallel Example: User Story 1

```bash
# Launch all US1 test-authoring tasks together:
Task: "BOM scenario test in tests/test_importer.py"
Task: "CRLF/LF scenario tests in tests/test_importer.py"
Task: "RFC 4180 quoting scenario test in tests/test_importer.py"
Task: "End-to-end contract example test in tests/test_importer.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: US1
4. **STOP and VALIDATE**: Run US1 tests independently
5. Proceed only after US1 is green

### Incremental Delivery

1. Setup + Foundational → parsing infrastructure ready
2. US1 → reliable parsing validated (MVP)
3. US2 → duplicate + field-count rejection with line numbers
4. US3 → atomic output
5. Polish → quickstart + full-suite verification

### Notes

- [P] tasks = different test cases/files, no dependencies
- [Story] label maps task to specific user story for traceability
- Do not modify `specs/001-feature/spec.md` or any existing app code outside `src/pricing/importer.py` and `tests/test_importer.py`
- Stop at any checkpoint to validate the story independently
