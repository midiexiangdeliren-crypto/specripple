# Tasks: Robust CSV Invoice Import

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/import_file.md, quickstart.md

**Tests**: Test tasks are included — the spec's independent tests, quickstart.md validation scenarios, and the user request explicitly call for test steps in `tests/test_importer.py`.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story. All code changes are confined to `src/pricing/importer.py` and `tests/test_importer.py` (plan.md Structure Decision).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root (per plan.md)

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm baseline before any changes; nothing new to scaffold (structure already exists)

- [x] T001 Verify baseline: run `python -m pytest tests/test_importer.py -v` and confirm the existing importer suite passes before modification (per plan.md, existing code in src/pricing/importer.py)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core pieces required by ALL user stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T002 Add `ImportResult` dataclass (fields `invoices: list[Invoice]`, `duplicates: dict[str, list[int]]`, `output_files: list[Path]` per data-model.md `ImportResult.invoices` / `ImportResult.duplicates` / `ImportResult.output_files`) in src/pricing/importer.py
- [x] T003 Confirm `CsvImportError` carries `message` and `line: int | None` per data-model.md `CsvImportError.line`; extend it in src/pricing/importer.py if `line` is not already surfaced
- [x] T004 Implement `import_file(path, out_dir)` two-phase skeleton in src/pricing/importer.py per contracts/import_file.md: Phase 1 parses/validates entirely in memory with no filesystem writes; Phase 2 (publish) runs only after full validation — create `out_dir` if absent, write artifacts temp-then-replace, return `ImportResult` (research.md R5)

**Checkpoint**: Foundation ready — parsing/validation and atomic publish skeleton in place

---

## Phase 3: User Story 1 - Import standard and awkward CSV encodings (Priority: P1) 🎯 MVP

**Goal**: Files with UTF-8 BOM, CRLF, LF (and CR) all parse to identical, uncontaminated records (FR-001, FR-002, FR-010; SC-001)

**Independent Test**: Provide a CSV with BOM and CRLF line endings, run the import, verify parsed records match file contents exactly (spec.md US1)

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T005 [P] [US1] Add tests in tests/test_importer.py: same content saved as UTF-8+BOM+CRLF, UTF-8+CRLF, UTF-8+LF produce identical `Invoice` lists, first header field has no BOM characters, no field value contains a trailing `\r`, and no phantom empty records (quickstart.md scenario 1; SC-001)

### Implementation for User Story 1

- [x] T006 [US1] Open input with `encoding="utf-8-sig"` and `newline=""` in src/pricing/importer.py, parse via stdlib `csv` reader so BOM is stripped and CRLF/LF/CR line endings yield identical records (research.md R1, R2; FR-001, FR-002, FR-010)

**Checkpoint**: User Story 1 independently functional — run `python -m pytest tests/test_importer.py -v`

---

## Phase 4: User Story 4 - Atomic output (Priority: P1)

**Goal**: Output appears in `out_dir` completely only on success; failures leave `out_dir` exactly as it was, never created if absent (FR-006, FR-007, FR-013; SC-004, SC-005)

**Independent Test**: Trigger a failure partway through processing and verify no partial artifacts; import a valid file and verify complete output appears (spec.md US4)

### Tests for User Story 4 ⚠️

- [x] T007 [P] [US4] Add tests in tests/test_importer.py for atomicity: (a) valid file into empty `out_dir` produces complete output; (b) malformed-row/duplicate-id failure with pre-populated `out_dir` leaves prior results byte-identical and adds no stray files; (c) failed import does NOT create a non-existent `out_dir` (quickstart.md scenario 5; FR-007, FR-013; SC-004, SC-005)

### Implementation for User Story 4

- [x] T008 [US4] Finalize the publish phase of `import_file` in src/pricing/importer.py: all validation failures raised before any filesystem write; `out_dir` created only at publish time after full validation; output artifacts written via temp-then-replace (`os.replace`) per research.md R5 (FR-006, FR-007, FR-013)

**Checkpoint**: User Stories 1 AND 4 (the two P1 stories) independently functional

---

## Phase 5: User Story 2 - Correct handling of quoted fields (Priority: P2)

**Goal**: RFC 4180 quoting — quoted fields keep embedded commas and line breaks, doubled quotes unescaped (FR-003; SC-002)

**Independent Test**: Import a CSV with embedded commas, doubled quotes, and embedded line breaks; verify field values match the RFC 4180 interpretation (spec.md US2)

### Tests for User Story 2 ⚠️

- [x] T009 [P] [US2] Add tests in tests/test_importer.py for RFC 4180 quoting: quoted field containing commas keeps correct field count; `"say ""hi"""` → `say "hi"`; quoted field with embedded newline stays one logical record retaining the line break (quickstart.md scenario 2; SC-002)

### Implementation for User Story 2

- [x] T010 [US2] Ensure parsing in src/pricing/importer.py uses the stdlib `csv` module default dialect (`excel`, `QUOTE_MINIMAL`, `doublequote=True`) so RFC 4180 quoting holds even with the custom line-number tracking; no hand-rolled quote handling (research.md R2, R3; FR-003)

**Checkpoint**: User Stories 1, 4, and 2 independently functional

---

## Phase 6: User Story 3 - Duplicate id detection with line numbers (Priority: P2)

**Goal**: Duplicate ids abort the import; error cites the first physical line of the second occurrence and lists all occurrence line numbers (FR-004, FR-009; SC-003, SC-006)

**Independent Test**: Import a CSV with duplicated ids and verify the result reports each duplicated id with all its line numbers (spec.md US3)

### Tests for User Story 3 ⚠️

- [x] T011 [P] [US3] Add tests in tests/test_importer.py for duplicates: id repeated on lines 3 and 7 raises `CsvImportError` with `line == 7` and a message listing lines 3 and 7; multiple distinct duplicated ids each reported with their own lines; unique-id file imports cleanly with no duplicate warnings; duplicate check still cites correct physical lines when a quoted field spans multiple text lines (quickstart.md scenario 3; research.md R4; SC-003, SC-006)

### Implementation for User Story 3

- [x] T012 [US3] Implement duplicate-id detection in src/pricing/importer.py: maintain `id → [physical line numbers]` while reading, using `reader.line_num` (not a naive row counter) so quoted embedded newlines count correctly; on the second occurrence of any id raise `CsvImportError` with `line` = first physical line of the second occurrence and a message embedding the id and all occurrence line numbers, before any output is written (data-model.md `CsvImportError.line` and duplicate rule; contracts/import_file.md error example `duplicate id 'INV-1' on lines 3, 7 (line=7)`; research.md R4)

**Checkpoint**: All user stories independently functional

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Edge cases and final validation affecting multiple stories

- [x] T013 [P] Add edge-case tests in tests/test_importer.py: zero-byte file raises `CsvImportError` with `line == 1`; header-only file imports successfully with zero invoices and valid (empty) output; first malformed row (wrong field count or unparseable amount/unknown currency) aborts with its physical line number and no output; nonexistent/unreadable input produces a clear error with no output (quickstart.md scenario 6; FR-011, FR-012, FR-008)
- [x] T014 Run the full validation suite `python -m pytest tests/test_importer.py -v` and the quickstart.md scenarios 1–6; confirm every failure assertion checks both the error (message + line number) and that `out_dir` is unchanged/non-created

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — run first
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phases 3–6)**: In priority order P1 → P1 → P2 → P2 (US1 → US4 → US2 → US3); all depend only on Phase 2
- **Polish (Phase 7)**: Depends on all user stories being complete

### User Story Dependencies

- **US1 (P1)**: After Phase 2 — no dependency on other stories
- **US4 (P1)**: After Phase 2; finalizes the publish skeleton built in T004
- **US2 (P2)**: After Phase 2; verifies quoting interacts correctly with T006's open settings
- **US3 (P2)**: After Phase 2; line-number tracking builds on the reader set up in T006/T010

### Within Each User Story

- Tests written first, confirmed FAILING, then implementation
- All implementation is in src/pricing/importer.py, so implementation tasks within/between stories are sequential

### Parallel Opportunities

- Test tasks T005, T007, T009, T011, T013 could be written independently but all target tests/test_importer.py — treat as sequential edits to the same file or merge carefully; they are marked [P] because they are logically independent
- No cross-file parallelism exists: implementation is a single module (plan.md Structure Decision)

---

## Implementation Strategy

### MVP First (US1 + US4 — the two P1 stories)

1. Complete Phase 1: Setup (baseline suite passes)
2. Complete Phase 2: Foundational (ImportResult, CsvImportError.line, import_file skeleton)
3. Complete Phase 3 (US1) and Phase 4 (US4)
4. **STOP and VALIDATE**: encodings identical, atomicity guaranteed

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. US1 → test independently (MVP increment with US4)
3. US2 → quoting correctness
4. US3 → duplicate diagnostics
5. Polish → edge cases and full quickstart validation

---

## Notes

- [P] tasks = logically independent (same-file conflicts noted above)
- [Story] label maps task to specific user story for traceability
- Verify tests fail before implementing (per template)
- Every error must cite a physical line number where applicable (FR-008, SC-006)
- All failure paths precede PUBLISH — no failure path touches `out_dir` (data-model.md state transitions)
