---
description: "Task list for 001-feature Activity Event Window Summarization"
---

# Tasks: Activity Event Window Summarization

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/summarize.md, quickstart.md

**Tests**: Included — quickstart.md and plan.md specify pytest validation via `tests/test_summarize.py` in the implementation phase.

**Organization**: Tasks are grouped by user story. All production code lands in the single existing module `app.py` (per plan.md Structure Decision); each story's tasks must therefore run sequentially, while test-file tasks can run in parallel with each other.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Include exact file paths in descriptions

## Path Conventions

- Single project: `app.py` at repository root, `tests/` at repository root (per plan.md).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the environment for implementation. No new project structure is needed — `app.py` already exists and holds the `summarize` entry point (contracts/summarize.md).

- [ ] T001 Verify Python 3 is available on PATH and the existing `app.py` entry point is importable from the repository root (`python -c "import app"`)
- [ ] T002 [P] Create the `tests/` directory at the repository root with an empty `tests/test_summarize.py` placeholder (pytest collection target per plan.md Testing context)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Input-validation foundation shared by all user stories — row well-formedness checking per data-model.md Event entity and research.md R-3.

- [ ] T003 Implement the row validation helper inside `app.py`: a row is malformed if it is not a sequence of exactly 4 elements, or per the canonical rules in `data-model.md` `Event.event_id` (must be str), `Event.user` (must be str), `Event.kind` (must be str), and `Event.minute` (must be int, with `bool` explicitly rejected as it subclasses int); malformed rows are silently skipped, never raising (FR-006, FR-007; research.md R-3)

**Checkpoint**: Validation rules ready — user stories build on this helper.

---

## Phase 3: User Story 1 — Count events per user and kind within a window (Priority: P1) 🎯 MVP

**Goal**: `summarize(events, start, end)` returns `{user: {kind: count}}` counting only well-formed events whose minute falls within the inclusive window `[start, end]`.

**Independent Test**: Submit a small set of well-formed events spanning inside and outside the window and verify the returned counts per user and kind (spec.md US1 Independent Test).

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T004 [P] [US1] Write pytest tests in `tests/test_summarize.py` covering acceptance scenarios US1-1..US1-4 (quickstart.md S1–S4): inclusive bounds at minutes 0/5/10 vs. out-of-window 15; per-user per-kind counts (`alice` 2×login+1×logout, `bob` 1×login); users with zero in-window events absent (FR-009); empty input returns `{}` (FR-008); assert against the examples in contracts/summarize.md
- [ ] T005 [P] [US1] Write pytest edge-case tests in `tests/test_summarize.py` covering quickstart.md S10 (inverted window `summarize(events, 10, 0)` → `{}`) and S11 (single-minute window `start == end == 5`, only minute-5 counted) per `data-model.md` `Window.start`/`Window.end` rules

### Implementation for User Story 1

- [ ] T006 [US1] Implement the core `summarize(events, start, end)` function in `app.py` per the signature in contracts/summarize.md: single O(n) pass (research.md R-7); filter with inclusive bounds `start <= minute <= end` per `data-model.md` `Window.start`/`Window.end` (FR-001); aggregate counts into nested `{user: {kind: count}}` buckets (FR-002); return `{}` for empty input, none-in-window, or inverted window per FR-008 and `data-model.md` Summary rules (depends on T003)
- [ ] T007 [US1] Run `python -m pytest tests/ -v` from the repository root and verify all US1 tests pass; also run the quickstart.md §1 smoke check expecting `{'alice': {'login': 1}}` (depends on T004, T005, T006)

**Checkpoint**: User Story 1 fully functional and independently testable — MVP deliverable.

---

## Phase 4: User Story 2 — Tolerate out-of-order arrival (Priority: P2)

**Goal**: Arrival order never affects the summary (FR-005).

**Independent Test**: Submit the same events twice — chronological and shuffled — and verify byte-identical summaries via `json.dumps(summary, sort_keys=True)` (spec.md US2 Independent Test; contracts/summarize.md JSON representation).

### Tests for User Story 2

- [ ] T008 [P] [US2] Write pytest tests in `tests/test_summarize.py` covering US2 acceptance scenarios (quickstart.md S5): identical batch in sorted vs. shuffled order yields identical `json.dumps(..., sort_keys=True)` output (SC-002); an in-window event arriving after later-timestamped events is counted normally (depends on T007)

### Implementation for User Story 2

- [ ] T009 [US2] Verify/complete order-independence in `app.py`: the per-event bucket counting in `summarize` must be content-determined — each counted event contributes +1 to a fixed (user, kind) bucket regardless of position in the input iteration, with no reliance on iteration order (FR-005; research.md R-5). Adjust only if the T006 implementation assumed ordering (depends on T008)

**Checkpoint**: User Stories 1 AND 2 both work independently.

---

## Phase 5: User Story 3 — De-duplicate events by ID (Priority: P2)

**Goal**: Each event ID contributes at most once, globally, first well-formed occurrence wins (FR-003, FR-004).

**Independent Test**: Submit a batch containing repeated event IDs and verify each ID contributes exactly once (spec.md US3 Independent Test).

### Tests for User Story 3

- [ ] T010 [P] [US3] Write pytest tests in `tests/test_summarize.py` covering US3 acceptance scenarios (quickstart.md S6, S7, S12): same ID repeated N times counts once (SC-004); two distinct IDs with identical user/kind/minute both count; duplicate ID with differing content (different user/minute) — first well-formed occurrence wins, later occurrences ignored regardless of content, and malformed rows never claim their ID (depends on T009)

### Implementation for User Story 3

- [ ] T011 [US3] Implement global de-duplication in `app.py` inside `summarize`: maintain a set of seen event IDs across the whole call; add the ID only after the row passes the validation helper (T003) so a malformed first occurrence never registers its ID; skip any later row whose ID is already seen, even if content differs; dedup scope is per call, not persisted (FR-003, FR-004; `data-model.md` `Event.event_id` first-well-formed-occurrence-wins rule; research.md R-4) (depends on T010)

**Checkpoint**: All of US1, US2, US3 independently functional.

---

## Phase 6: User Story 4 — Ignore malformed entries without aborting (Priority: P1)

**Goal**: Malformed rows are silently skipped; all remaining well-formed rows are still summarized (FR-006, FR-007).

**Independent Test**: Submit a batch mixing well-formed events with a variety of malformed ones and verify the summary matches the counts of the well-formed events alone (spec.md US4 Independent Test).

### Tests for User Story 4

- [ ] T012 [P] [US4] Write pytest tests in `tests/test_summarize.py` covering US4 acceptance scenarios (quickstart.md S8, S9): valid batch + one malformed row of each kind — wrong arity (3 or 5 elements), non-str `event_id`/`user`/`kind` (None, int), non-int `minute` (`True`, `"5"`) per `data-model.md` `Event.minute` bool-rejection rule — yields counts of valid rows only with no exception; batch where every entry is malformed yields `{}` with no error (FR-008); verify SC-003 (adding a malformed entry changes no count) (depends on T011)

### Implementation for User Story 4

- [ ] T013 [US4] Wire the validation helper (T003) into the `summarize` pass in `app.py`: apply it as the first per-row check, skip malformed rows silently before any dedup or window logic, and confirm no code path raises for malformed input per the Error behavior section of contracts/summarize.md (FR-006, FR-007) (depends on T012)
- [ ] T014 [US4] Run `python -m pytest tests/ -v` from the repository root and verify the full suite (US1–US4) passes with exit code 0 (depends on T013)

**Checkpoint**: All user stories independently functional; full suite green.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: End-to-end validation and performance confirmation across all stories.

- [ ] T015 Run the quickstart.md §3 end-to-end scenario matrix S1–S12 via the existing pytest cases in `tests/test_summarize.py` and confirm every expected output matches (SC-001)
- [ ] T016 Run the quickstart.md §4 performance sanity check (5000-event batch) against `app.py` and confirm latency is imperceptible — single-digit to low-double-digit milliseconds (SC-005; research.md R-7 O(n) single pass)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — T001 and T002 can run in parallel.
- **Foundational (Phase 2)**: Depends on Setup — T003 must exist before any user-story implementation.
- **US1 (Phase 3)**: Tests T004/T005 (parallel) → implementation T006 → verification T007.
- **US2 (Phase 4)**: Depends on US1 completion (T007); tests T008 → implementation T009.
- **US3 (Phase 5)**: Depends on US2 completion (T009); tests T010 → implementation T011.
- **US4 (Phase 6)**: Depends on US3 completion (T011); tests T012 → implementation T013 → full-suite verification T014.
- **Polish (Phase 7)**: Depends on all user stories complete (T014).

### User Story Dependencies

- US1 → US2 → US3 → US4 are sequenced because all production code lands in the single file `app.py` (plan.md Structure Decision); no two implementation tasks may edit `app.py` concurrently.
- Each story's test task (written first) and implementation task are separable; test tasks marked [P] touch only `tests/test_summarize.py`.

### Parallel Opportunities

- T001 ∥ T002 (Phase 1)
- T004 ∥ T005 (US1 tests, distinct scenarios, same file — coordinate or write in one pass)
- T008, T010, T012 could be drafted in parallel in principle, but they are sequenced by their stories' dependencies; within each story, tests are written before implementation.
- All production tasks (T003, T006, T009, T011, T013) are strictly sequential on `app.py`.

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 (Setup) and Phase 2 (Foundational validation helper)
2. Complete Phase 3 (US1): windowed per-user per-kind counting
3. **STOP and VALIDATE**: run T007 (pytest US1 subset + quickstart smoke check)
4. MVP deliverable ready — the core P1 value is functional

### Incremental Delivery

1. Setup + Foundational → validation rules ready
2. Add US1 → validate (MVP)
3. Add US2 → order-independence validated via byte-identical JSON comparison
4. Add US3 → dedup validated; SC-004 holds
5. Add US4 → malformed tolerance validated; SC-003 holds; full suite green
6. Polish → quickstart matrix + performance check

---

## Notes

- All production changes go into `app.py` only; no other source files are created or modified (this tasks.md and `tests/test_summarize.py` are the only new files).
- [P] tasks = different files or no dependencies.
- Tests are written before implementation within each story and must FAIL first.
- Commit after each task or logical group.
- Stop at any checkpoint to validate the story independently.
