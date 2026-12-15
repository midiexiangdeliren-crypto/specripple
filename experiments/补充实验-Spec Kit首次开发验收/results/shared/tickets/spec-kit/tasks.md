# Tasks: Ticket Queue Cursor Pagination

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/list_tickets.md, quickstart.md

**Tests**: Included. plan.md's Technical Context specifies pytest as the testing approach, and quickstart.md defines pytest-based validation; test tasks are listed first in each story phase.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Single project at repository root: `app.py`, `tests/` per plan.md structure

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the existing project structure is ready for implementation

- [ ] T001 Verify repository structure matches plan.md: `app.py` exists with the `list_tickets(tickets, limit, after=None, status=None)` signature raising NotImplementedError, and `tests/` directory is present or creatable. Do NOT modify `app.py` in this phase; only confirm its current state.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core building blocks shared by all user stories — sorting, cursor encode/decode, input validation

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T002 [P] Implement the sort-key helper `(-priority, created_minute, ticket_id)` ascending in `app.py`, applying the canonical field constraints from `data-model.md` `Ticket.ticket_id` (unique, stable, final tie-break — string ascending), `data-model.md` `Ticket.priority` (higher value = more urgent, sorted descending via negation), and `data-model.md` `Ticket.created_minute` (sorted ascending). No reliance on input order.
- [ ] T003 [P] Implement opaque URL-safe base64 cursor encode/decode in `app.py` per `data-model.md` `Cursor`: encode JSON `{"p": priority, "c": created_minute, "t": ticket_id}` (the sort-key tuple of the last ticket on the previous page); decode must raise `ValueError` on undecodable base64, invalid JSON, or wrong shape. Task-specific addition: the decoded shape check must verify exactly the keys `p`, `c`, `t` with comparable values (this narrows "wrong shape" to a concrete check).
- [ ] T004 Implement input validation in `app.py` per `contracts/list_tickets.md` Errors table: raise `ValueError` when `limit` is not None and `limit < 1`; apply the default page size 20 when `limit` is None (decision R3 in `research.md`). `status=None` includes all statuses per `data-model.md` `Ticket.status` (filterable by equality).

**Checkpoint**: Sorting, cursor codec, and validation helpers ready — user story implementation can now begin

---

## Phase 3: User Story 1 - Browse ticket queue page by page (Priority: P1) 🎯 MVP

**Goal**: Return one page of ticket IDs ordered priority-desc, created-asc, ID-asc, with a working cursor chain until the queue is exhausted.

**Independent Test**: Prepare tickets with mixed priorities and creation times, request pages of a given size, verify each page's contents, ordering, and cursor chain ends with no next page.

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T005 [P] [US1] Write tests in `tests/test_list_tickets.py` for ordering and first page: distinct priorities and creation times return IDs ordered by higher priority first then earlier creation first, with a non-None next cursor pointing at the last ticket of the page (spec.md US1 acceptance scenario 1; FR-001, FR-002).
- [ ] T006 [P] [US1] Write tests in `tests/test_list_tickets.py` for cursor chaining: consecutive pages resume exactly where the previous stopped with no tickets skipped, repeated, or reordered (spec.md US1 acceptance scenario 2; FR-003).
- [ ] T007 [P] [US1] Write tests in `tests/test_list_tickets.py` for page boundaries: exact-multiple page size ends with next_cursor None and a further request yields `([], None)`; page size larger than remaining tickets returns all remaining tickets with next_cursor None (spec.md US1 acceptance scenarios 3–4; FR-008, FR-011).
- [ ] T008 [P] [US1] Write tests in `tests/test_list_tickets.py` for error and edge cases per `contracts/list_tickets.md`: `limit=0` raises `ValueError`; malformed cursor `after="!!!not-a-cursor!!!"` raises `ValueError` (FR-009); empty dataset returns `([], None)`; caller's `tickets` list is not mutated (plan.md constraint: pure function).

### Implementation for User Story 1

- [ ] T009 [US1] Implement keyset pagination in `list_tickets` in `app.py`: filter nothing, sort rows by the Phase 2 sort key (FR-001, FR-002, FR-005), select rows with sort key strictly greater than the decoded `after` cursor key per `data-model.md` `Cursor` resume semantics (position-based, no row lookup — deleted-ticket safe per FR-010), take at most `limit` rows, return `(list of `data-model.md` `Page.ticket list` ticket_id strings, next cursor or None per `data-model.md` `Page.next cursor`)`. Task-specific narrowing: the next cursor is emitted only when at least one row remains after this page's last row in the full ordering (FR-003, FR-008).
- [ ] T010 [US1] Run `python -m pytest tests/test_list_tickets.py -v` and confirm all US1 tests pass (quickstart.md scenarios 1–2).

**Checkpoint**: User Story 1 fully functional and independently testable — MVP queue browsing works

---

## Phase 4: User Story 2 - Filter queue by status (Priority: P2)

**Goal**: Optional single-status filter applied before ordering and pagination; cursors work identically within the filtered set.

**Independent Test**: Prepare tickets with several statuses, request pages with a status filter, verify only matching tickets appear across all pages while ordering and cursor behavior are unchanged.

### Tests for User Story 2

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T011 [P] [US2] Write tests in `tests/test_list_tickets.py` for status filtering: every ticket on every page has the requested status and US1 ordering applies to the filtered set (spec.md US2 acceptance scenario 1; FR-006); pagination with the same filter + cursor continues deterministically within the filtered set (scenario 2).
- [ ] T012 [P] [US2] Write tests in `tests/test_list_tickets.py` for filter edge cases: status matching no tickets returns `([], None)` distinguishable from an invalid request (spec.md US2 acceptance scenario 3; `contracts/list_tickets.md` Errors table); `status=None` includes all statuses (FR-007); unfiltered `data-model.md` `Ticket.status` values compare by equality only.

### Implementation for User Story 2

- [ ] T013 [US2] Implement status filtering in `list_tickets` in `app.py`: filter rows by `data-model.md` `Ticket.status` equality first, then sort the filtered rows, then paginate (decision R6 in `research.md`; FR-006, FR-007). Task-specific note: a cursor recorded under a different status filter is safe — position semantics still hold within the new filtered ordering (research.md R6, documented as undefined-but-safe).
- [ ] T014 [US2] Run `python -m pytest tests/test_list_tickets.py -v` and confirm all US1+US2 tests pass (quickstart.md scenario 3).

**Checkpoint**: User Stories 1 AND 2 both work independently

---

## Phase 5: User Story 3 - Stable pagination over tied tickets (Priority: P3)

**Goal**: Tickets sharing both priority and creation time paginate deterministically with stable page boundaries.

**Independent Test**: Prepare many tickets sharing the same priority and creation time, walk all pages repeatedly, verify the concatenated page contents are a fixed, stable sequence with no duplicates or omissions.

### Tests for User Story 3

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T015 [P] [US3] Write tests in `tests/test_list_tickets.py` for tie determinism: many tickets with identical priority and identical creation time produce an identical page sequence on every retrieval, each ticket exactly once (spec.md US3 acceptance scenario 1; FR-004, FR-005, FR-012); shuffle input row order before each run to prove no reliance on input order.
- [ ] T016 [P] [US3] Write tests in `tests/test_list_tickets.py` for boundary stability and resume safety: a page boundary falling between fully tied tickets assigns each ticket to the same page on repeated identical requests with an unambiguous cursor (spec.md US3 acceptance scenario 2); deleting the cursor's referenced ticket between pages yields the next surviving row with no duplicates or omissions (FR-010); new higher-priority tickets arriving between requests do not duplicate previously seen tickets into later pages (spec edge case).

### Implementation for User Story 3

- [ ] T017 [US3] Verify/complete tie-break behavior in `app.py`: the `data-model.md` `Ticket.ticket_id` ascending final tie-break (Phase 2 sort key) must make page boundaries stable across fully tied tickets; confirm keyset comparison `row_key > cursor_key` per `data-model.md` `Cursor` makes deletion inherently safe (research.md R5). Adjust implementation only if T015/T016 reveal gaps.
- [ ] T018 [US3] Run `python -m pytest tests/test_list_tickets.py -v` and confirm all tests pass, including repeated-run determinism (quickstart.md scenario 2 tie case).

**Checkpoint**: All user stories independently functional

---

## Phase N: Polish & Cross-Cutting Concerns

**Purpose**: Final validation across all stories

- [ ] T019 Run the full quickstart validation `python -m pytest tests/ -v` (quickstart.md) and manually verify the contract example in `specs/001-feature/contracts/list_tickets.md` produces `["T2", "T1"]` then `["T3"]` with `cur is None`, and `["T2", "T1"]` with `cur is None` for the status-filtered call.
- [ ] T020 Confirm `list_tickets` in `app.py` satisfies all contract Guarantees: deterministic output, no duplication/omission when walking pages, safe resume on new arrivals, pure function with no I/O and no mutation of `tickets` (`contracts/list_tickets.md`).

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Phase 2 completion; proceed in priority order P1 → P2 → P3
- **Polish (Final Phase)**: Depends on all user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Depends only on Phase 2 (sort key, cursor codec, validation)
- **User Story 2 (P2)**: Builds on US1's paginated `list_tickets`; independently testable via the status filter
- **User Story 3 (P3)**: Verification-focused; depends on US1's keyset mechanics (the ID tie-break from Phase 2 already provides determinism)

### Within Each User Story

- Tests first (must FAIL before implementation)
- Implementation after its tests exist
- Test-run task last to confirm the checkpoint

### Parallel Opportunities

- T002, T003, T004 within Phase 2 touch distinct concerns in the same file — parallelizable by section but coordinate edits to `app.py`
- All test-writing tasks ([P]) within a story phase can run in parallel (same file, distinct test cases)
- Different user stories can be worked on sequentially by priority

---

## Parallel Example: Foundational Phase

```bash
# Launch Phase 2 helper implementations together (distinct functions in app.py):
Task: "T002 Sort-key helper in app.py"
Task: "T003 Cursor codec in app.py"
Task: "T004 Input validation in app.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: `python -m pytest tests/test_list_tickets.py -v`
5. The MVP queue browse is usable

### Incremental Delivery

1. Setup + Foundational → helpers ready
2. Add US1 → test → MVP!
3. Add US2 → test → filtered queue
4. Add US3 → test → deterministic ties guaranteed
5. Polish: contract example + guarantees check

---

## Notes

- [P] tasks = different files or independent concerns, no blocking dependencies
- [Story] label maps task to specific user story for traceability
- Each user story is independently completable and testable
- Verify tests fail before implementing
- `app.py` already contains the fixed signature; implementation tasks fill it in, never rename it
- Stop at any checkpoint to validate a story independently
