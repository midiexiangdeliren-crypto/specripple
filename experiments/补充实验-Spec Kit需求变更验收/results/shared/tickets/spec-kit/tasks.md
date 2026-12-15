# Tasks: Newest-First Ordering Option for Ticket Queue

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/list_tickets.md, quickstart.md

**Tests**: Included. plan.md's Technical Context specifies pytest as the testing approach and quickstart.md defines pytest-based validation; test tasks are listed first in each story phase. Pre-existing tests in `tests/test_list_tickets.py` must keep passing throughout.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Single project at repository root: `app.py`, `tests/` per plan.md structure

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the existing project structure is ready for the change

- [ ] T001 Verify `app.py` currently exposes `list_tickets(tickets, limit, after=None, status=None)` and `tests/test_list_tickets.py` passes with `python -m pytest tests/ -v`. Do NOT modify either file in this phase; only record the baseline.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core building blocks shared by all user stories — ordering-aware sort key and cursor ordering marker

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T002 Parameterize the sort-key helper in `app.py` per `data-model.md` Sort keys: default key `(-priority, created_minute, ticket_id)`; newest-first key `(-priority, -created_minute, ticket_id)` (research.md R1). Task-specific narrowing: the ticket-ID component stays ascending in both keys — do not reverse the whole result list (would violate `spec.md` FR-003).
- [ ] T003 Extend the cursor codec in `app.py` per `data-model.md` Cursor: encode `"nf": bool` alongside `p`/`c`/`t`; on decode, missing `nf` defaults to `False` (backward compatibility, `spec.md` FR-009), a non-boolean `nf` is malformed → `ValueError` (research.md R2). Task-specific narrowing: the decode shape check must now verify exactly the keys `p`, `c`, `t`, `nf` for new cursors while still accepting legacy three-key cursors as `nf=False`.

**Checkpoint**: Ordering-aware sort key and ordering-marked cursors ready — user story implementation can begin

---

## Phase 3: User Story 1 - Request newest-first ordering within a priority (Priority: P1) 🎯 MVP

**Goal**: `newest_first=True` returns priority-desc, minute-desc, ID-asc ordering; omitting the flag is unchanged.

**Independent Test**: Request the queue with the flag enabled over mixed data and verify order; repeat with full ties to confirm identity-ascending tie-break.

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T004 [P] [US1] Write tests in `tests/test_list_tickets.py` for newest-first ordering: distinct priorities/minutes return priority desc then later minute first; within one priority the new ordering is the reverse of the default within-priority order (spec.md US1 acceptance scenarios 1–2; FR-002).
- [ ] T005 [P] [US1] Write tests in `tests/test_list_tickets.py` for the tie rule: tickets tied on priority and minute are ordered by ticket ID ascending under `newest_first=True`, same direction as default (spec.md US1 acceptance scenario 3; FR-003).
- [ ] T006 [P] [US1] Write tests in `tests/test_list_tickets.py` for keyword-only mechanics and compatibility: `newest_first` cannot be passed positionally; explicit `newest_first=False` and omission produce identical output to the documented default behavior (spec.md US3 acceptance scenario 1; FR-001, FR-004); pre-existing US1/US2/US3 test classes in `tests/test_list_tickets.py` pass unchanged.

### Implementation for User Story 1

- [ ] T007 [US1] Add keyword-only `newest_first=False` to the `list_tickets` signature in `app.py` (plan.md Summary; research.md R5) and select the ordering-specific sort key from T002 for filtering-free ordering and pagination (spec.md FR-001, FR-002).
- [ ] T008 [US1] Run `python -m pytest tests/ -v` and confirm new US1 tests pass and all pre-existing tests still pass (quickstart.md scenarios 1–2).

**Checkpoint**: User Story 1 fully functional and independently testable — newest-first ordering works, default untouched

---

## Phase 4: User Story 2 - Pagination continues in the requested ordering (Priority: P2)

**Goal**: Cursors produced under newest-first continue paging in that ordering, on plain and status-filtered pages, with deleted-ticket resume safety.

**Independent Test**: Walk all pages of a newest-first queue (plain and status-filtered), verify concatenation matches the ordering exactly once; delete the cursor's referenced ticket mid-walk and verify safe resume.

### Tests for User Story 2

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T009 [P] [US2] Write tests in `tests/test_list_tickets.py` for newest-first cursor chaining: consecutive pages resume exactly in newest-first order with no skips, repeats, or reorders (spec.md US2 acceptance scenario 1; FR-005); page-boundary determinism between fully tied tickets under the new ordering (spec.md Edge Cases).
- [ ] T010 [P] [US2] Write tests in `tests/test_list_tickets.py` for status-filtered newest-first pages: every page matches the filter, ordering is newest-first within the filtered set, and cursors continue deterministically (spec.md US2 acceptance scenario 2; FR-006).
- [ ] T011 [P] [US2] Write tests in `tests/test_list_tickets.py` for deleted-ticket resume under newest-first: removing the cursor's referenced ticket mid-walk resumes from the recorded position with no duplicates or omissions among survivors (spec.md US2 acceptance scenario 3; FR-007); and for ordering-mismatch rejection per `contracts/list_tickets.md` Errors: newest-first cursor without the flag and default cursor with the flag both raise `ValueError` (FR-008).

### Implementation for User Story 2

- [ ] T012 [US2] Implement keyset resume with the ordering-specific sort key in `list_tickets` in `app.py`: compare row keys strictly greater than the decoded cursor key per `data-model.md` Cursor resume semantics — position-based, deleted-ticket safe in both orderings (research.md R4; FR-007). Task-specific narrowing: emit the next cursor only when rows remain after the page, encoding the request's ordering (`nf`) per T003.
- [ ] T013 [US2] Implement the ordering-match rule in `app.py` per `data-model.md` Cursor ordering match rule and `contracts/list_tickets.md` Errors: decoded `nf` must equal the request's `newest_first`, else raise `ValueError` (research.md R3; FR-008); legacy cursors (decoded `nf=False`) remain valid for default-ordering requests (FR-009).
- [ ] T014 [US2] Run `python -m pytest tests/ -v` and confirm all US1+US2 tests pass (quickstart.md scenarios 3–4).

**Checkpoint**: User Stories 1 AND 2 both work independently — newest-first pagination is complete

---

## Phase 5: User Story 3 - Default behavior unchanged (Priority: P2)

**Goal**: Prove compatibility: omitting the flag and using legacy cursors behave identically to the previous implementation.

**Independent Test**: Exercise the queue without the flag and with legacy-style cursors (plain, filtered, deleted-ticket) and compare against `previous-spec/quickstart.md` expectations.

### Tests for User Story 3

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation (these verify the compat guarantee end-to-end)**

- [ ] T015 [P] [US3] Write tests in `tests/test_list_tickets.py` for legacy cursor compatibility: a cursor crafted without the `nf` field (pre-change format, per `data-model.md` Cursor decode rule) paginates unchanged without the flag — plain, status-filtered, and after the referenced ticket is deleted (spec.md US3 acceptance scenarios 2–3; FR-009); new-format default cursors (`nf=false`) behave identically.
- [ ] T016 [P] [US3] Write tests in `tests/test_list_tickets.py` for unchanged error/edge surface with the flag absent: `limit < 1` raises, malformed cursor raises, unmatched status returns `([], None)`, empty dataset returns `([], None)`, caller's list not mutated (spec.md FR-010; `contracts/list_tickets.md` unmarked rows).

### Implementation for User Story 3

- [ ] T017 [US3] Verify compatibility in `app.py`: the default path (flag false or omitted) exercises exactly the previous sort key, cursor format (with `nf=false`), and validation from Phase 2; adjust only if T015/T016 reveal drift from `previous-spec/contracts/list_tickets.md` (spec.md FR-004, FR-010).
- [ ] T018 [US3] Run `python -m pytest tests/ -v` and confirm all tests pass, including the untouched pre-existing classes (quickstart.md scenario 1).

**Checkpoint**: All user stories independently functional — change is complete and compatible

---

## Phase N: Polish & Cross-Cutting Concerns

**Purpose**: Final validation across all stories

- [ ] T019 Run the full quickstart validation `python -m pytest tests/ -v` (quickstart.md) and manually verify the contract examples in `specs/001-feature/contracts/list_tickets.md`: default pages `["T2","T1"]`→`["T4"]`, first newest-first page (limit 3) `["T2","T4","T1"]`→`["T3"]`, and the status-filtered newest-first chain (limit 1) `["T4"]`→`["T1"]`.
- [ ] T020 Confirm `list_tickets` in `app.py` satisfies all contract Guarantees: backward compatibility when the flag is omitted, deterministic output in both orderings, no duplication/omission when walking pages, safe resume on deletions and new arrivals, pure function with no I/O and no mutation of `tickets` (`contracts/list_tickets.md`).

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Phase 2 completion; proceed in priority order P1 → P2 → P2 (US3 is the compatibility guarantee on top of US1/US2 mechanics)
- **Polish (Final Phase)**: Depends on all user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Depends only on Phase 2 (sort key, cursor marker)
- **User Story 2 (P2)**: Depends on US1's flag and ordering-aware key; adds resume semantics and the match rule
- **User Story 3 (P2)**: Depends on Phase 2 codec changes (legacy decode rule); verification-focused, best run after US2 so the full surface exists

### Within Each User Story

- Tests first (must FAIL before implementation)
- Implementation after its tests exist
- Test-run task last to confirm the checkpoint

### Parallel Opportunities

- T002, T003 in Phase 2 touch distinct helpers in the same file — parallelizable by section but coordinate edits to `app.py`
- All test-writing tasks ([P]) within a story phase can run in parallel (same file, distinct test cases)
- Stories proceed sequentially by priority; within-story tasks are ordered

---

## Parallel Example: Foundational Phase

```bash
# Launch Phase 2 helper changes together (distinct functions in app.py):
Task: "T002 Ordering-aware sort key in app.py"
Task: "T003 Cursor nf marker in app.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: `python -m pytest tests/ -v`
5. The newest-first ordering works and defaults are untouched

### Incremental Delivery

1. Setup + Foundational → ordering-aware key and cursor marker ready
2. Add US1 → test → MVP ordering
3. Add US2 → test → newest-first pagination + mismatch rejection
4. Add US3 → test → compatibility proven
5. Polish: contract examples + guarantees check

---

## Notes

- [P] tasks = distinct test cases or helpers, no blocking dependencies
- [Story] label maps task to specific user story for traceability
- Each user story is independently completable and testable
- Verify tests fail before implementing
- `app.py` keeps the existing function name and positional parameters; only the keyword-only `newest_first` is added
- Stop at any checkpoint to validate a story independently
