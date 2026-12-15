---
description: "Task list for 001-feature Kind-Filtered Event Summarization"
---

# Tasks: Kind-Filtered Event Summarization

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/summarize.md, quickstart.md

**Tests**: Included — plan.md and quickstart.md specify pytest validation via `tests/test_summarize.py` in the implementation phase.

**Organization**: Tasks are grouped by user story. All production code lands in the single existing module `app.py` (per plan.md Structure Decision); each story's implementation tasks must therefore run sequentially, while test-file tasks can run in parallel with each other.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Include exact file paths in descriptions

## Path Conventions

- Single project: `app.py` at repository root, `tests/` at repository root (per plan.md).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the environment for the change. No new project structure is needed — `app.py` already holds the established `summarize` entry point (contracts/summarize.md).

- [ ] T001 Verify Python 3 is available on PATH and the existing `app.py` entry point is importable from the repository root (`python -c "import app"`)
- [ ] T002 [P] Verify `tests/test_summarize.py` exists (created in the previous feature's implementation); if absent, create an empty placeholder so pytest has a collection target

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Establish the changed signature and per-row pipeline skeleton shared by all user stories, per data-model.md processing pipeline and research.md R-1/R-3.

- [ ] T003 In `app.py`, change the `summarize` signature to `summarize(events, start, end, *, kinds=None)` per `data-model.md` `KindSelection.kinds` (keyword-only, default `None`; FR-101; research.md R-1), keeping the existing body behavior intact so all established tests still pass unchanged (FR-102)

**Checkpoint**: New signature in place; existing behavior fully preserved — user stories build on this.

---

## Phase 3: User Story 1 — Request a summary restricted to selected kinds (Priority: P1) 🎯 MVP

**Goal**: With a non-empty `kinds`, `summarize` counts only events whose kind is a member of `kinds` (FR-103).

**Independent Test**: Submit a batch with multiple kinds and `kinds` set to a subset; verify only selected kinds' counts appear (spec.md US1 Independent Test).

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T004 [P] [US1] Write pytest tests in `tests/test_summarize.py` covering US1 acceptance scenarios (quickstart.md S101–S103): login+logout batch with `kinds={'login'}` yields only login counts (FR-103); multiple selected kinds yield counts for selected kinds only; no matching kind yields `{}`; assert against the examples in contracts/summarize.md
- [ ] T005 [P] [US1] Write pytest edge-case tests in `tests/test_summarize.py` covering quickstart.md S113 (list-valued `kinds=['login']` behaves like `{'login'}`) and S112 (kinds + inverted window → `{}`) per `data-model.md` `KindSelection` rules and `Window` rules

### Implementation for User Story 1

- [ ] T006 [US1] Implement kind filtering in `summarize` in `app.py` per the `data-model.md` processing pipeline step 2: when `kinds` is non-empty, skip rows whose `kind` is not a member of `kinds`, using plain membership testing without copying or normalizing `kinds` (FR-103; research.md R-4) (depends on T003)

**Checkpoint**: User Story 1 independently functional — MVP deliverable of the change.

---

## Phase 4: User Story 2 — Omitting kinds preserves current behavior (Priority: P1)

**Goal**: Omitted or `None` `kinds` is behaviorally identical to the pre-change implementation (FR-102).

**Independent Test**: Run the established previous-feature scenarios (previous-spec quickstart S1–S12) without `kinds` and verify identical results; call once omitted and once with `kinds=None` and compare (spec.md US2 Independent Test).

### Tests for User Story 2

- [ ] T007 [P] [US2] Write pytest tests in `tests/test_summarize.py` covering US2 acceptance scenarios (quickstart.md S104–S106): the established scenarios from `previous-spec/quickstart.md` §3 (S1–S12) run without `kinds` produce the documented pre-change results (SC-101); omitted vs explicit `kinds=None` yields identical results; duplicate-ID handling without `kinds` unchanged (SC-004) (depends on T006)

### Implementation for User Story 2

- [ ] T008 [US2] Ensure the `kinds is None` path in `summarize` in `app.py` skips the filter step entirely (no always-true predicate, no membership testing overhead) so the established path is structurally unchanged (FR-102; research.md R-7). Adjust only if the T006 implementation unified the paths (depends on T007)

**Checkpoint**: User Stories 1 AND 2 both independently functional — change is backward compatible.

---

## Phase 5: User Story 3 — Kind filtering happens before deduplication (Priority: P2)

**Goal**: Unselected-kind occurrences of an ID never suppress selected-kind occurrences of the same ID; dedup still applies among selected rows (FR-104, FR-105).

**Independent Test**: Submit a batch where the same ID appears first with an unselected kind, then with a selected kind, and verify the selected occurrence is counted (spec.md US3 Independent Test).

### Tests for User Story 3

- [ ] T009 [P] [US3] Write pytest tests in `tests/test_summarize.py` covering US3 acceptance scenarios (quickstart.md S107–S109): `("e1","alice","logout",5)` then `("e1","alice","login",5)` with `kinds={'login'}` counts the login occurrence (SC-103); repeated selected-kind occurrences of one ID count once (FR-105); an ID occurring only with an unselected kind is not counted and does not claim its ID — verified by a subsequent selected-kind occurrence of the same ID being countable (depends on T008)

### Implementation for User Story 3

- [ ] T010 [US3] Enforce filter-before-dedup ordering in `summarize` in `app.py`: the kind filter (T006) runs BEFORE the `event_id in seen_ids` check, and a row dropped by the kind filter MUST NOT add its ID to `seen_ids` (FR-104; `data-model.md` pipeline step 2 note; research.md R-3). Dedup recording (step 4 of the pipeline) happens only for kind-selected, well-formed rows (depends on T009)

**Checkpoint**: All of US1, US2, US3 independently functional.

---

## Phase 6: User Story 4 — Empty kind selection yields an empty summary (Priority: P2)

**Goal**: `kinds=set()` (any empty collection) returns `{}` without falling back to unfiltered behavior (FR-106).

**Independent Test**: Call with `kinds=set()` over a batch that would otherwise produce counts and verify `{}` with no error (spec.md US4 Independent Test).

### Tests for User Story 4

- [ ] T011 [P] [US4] Write pytest tests in `tests/test_summarize.py` covering US4 acceptance scenarios (quickstart.md S110): a batch with well-formed in-window events and `kinds=set()` returns `{}` (SC-104); no exception raised; also cover `kinds=[]`/`kinds=()` equivalence per the `KindSelection` empty-collection rule (depends on T010)

### Implementation for User Story 4

- [ ] T012 [US4] Implement the empty-`kinds` case in `summarize` in `app.py`: when `kinds` is not None and is empty, return `{}` (research.md R-2; `data-model.md` `KindSelection` empty rule), ensuring no IDs are claimed and no error is raised (FR-106, FR-008) (depends on T011)
- [ ] T013 [US4] Run `python -m pytest tests/ -v` from the repository root and verify the full suite (established + new) passes with exit code 0 (depends on T012)

**Checkpoint**: All user stories independently functional; full suite green.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: End-to-end validation and performance confirmation across all stories.

- [ ] T014 Run the quickstart.md §3 scenario matrix S101–S113 via the existing pytest cases in `tests/test_summarize.py` and confirm every expected output matches (SC-101–SC-104)
- [ ] T015 Run the quickstart.md §4 performance sanity check (5000-event batch with `kinds`) against `app.py` and confirm latency is imperceptible — single-digit to low-double-digit milliseconds (SC-105)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — T001 and T002 can run in parallel.
- **Foundational (Phase 2)**: Depends on Setup — T003 (signature change) must exist before any user-story implementation.
- **US1 (Phase 3)**: Tests T004/T005 (parallel) → implementation T006.
- **US2 (Phase 4)**: Depends on US1 completion (T006); tests T007 → implementation T008.
- **US3 (Phase 5)**: Depends on US2 completion (T008); tests T009 → implementation T010.
- **US4 (Phase 6)**: Depends on US3 completion (T010); tests T011 → implementation T012 → full-suite verification T013.
- **Polish (Phase 7)**: Depends on all user stories complete (T013).

### User Story Dependencies

- US1 → US2 → US3 → US4 are sequenced because all production code lands in the single file `app.py` (plan.md Structure Decision); no two implementation tasks may edit `app.py` concurrently.
- Each story's test task (written first) and implementation task are separable; test tasks marked [P] touch only `tests/test_summarize.py`.

### Parallel Opportunities

- T001 ∥ T002 (Phase 1)
- T004 ∥ T005 (US1 tests, distinct scenarios, same file — coordinate or write in one pass)
- T007, T009, T011 could be drafted in parallel in principle, but they are sequenced by their stories' dependencies; within each story, tests are written before implementation.
- All production tasks (T003, T006, T008, T010, T012) are strictly sequential on `app.py`.

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 (Setup) and Phase 2 (signature change)
2. Complete Phase 3 (US1): kind filtering for non-empty `kinds`
3. **STOP and VALIDATE**: run T004/T005 tests + quickstart.md §1 smoke check
4. MVP deliverable ready — the core P1 value of the change is functional

### Incremental Delivery

1. Setup + Foundational → new signature in place, old behavior intact
2. Add US1 → kind filtering validated (MVP)
3. Add US2 → backward compatibility validated against established scenarios
4. Add US3 → filter-before-dedup ordering validated; SC-103 holds
5. Add US4 → empty-selection semantics validated; SC-104 holds; full suite green
6. Polish → quickstart matrix + performance check

---

## Notes

- All production changes go into `app.py` only; no other source files are created or modified (`tests/test_summarize.py` is extended).
- [P] tasks = different files or no dependencies.
- Tests are written before implementation within each story and must FAIL first.
- Commit after each task or logical group.
- Stop at any checkpoint to validate the story independently.
