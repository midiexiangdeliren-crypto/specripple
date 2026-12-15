# Tasks: In-Memory Stock Reservation

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Tests are included. plan.md designates `tests/test_reserve_batch.py` as the test location and quickstart.md defines validation scenarios 1–10 mapped to pytest; contracts/api.md is the function contract each test asserts against.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Single-project layout per plan.md: `app.py` at repository root, `tests/` at repository root.

**Constraint**: This authoring session MUST leave `app.py` unchanged; the tasks below describe what a later implementation session does.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Minimal initialization; project is already stubbed

- [ ] T001 Verify `app.py` contains the `reserve_batch(stock, requests, existing=None)` stub raising `NotImplementedError` and create the `tests/` directory per plan.md structure (do not modify `app.py` in this task)
- [ ] T002 [P] Create empty test module `tests/test_reserve_batch.py` with `from app import reserve_batch` import (will fail until US1 implementation lands)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core data handling shared by all user stories

- [ ] T003 In `app.py`, implement input-copy and result-plumbing skeleton inside `reserve_batch`: shallow-copy `stock` into a working dict on entry (per FR-007 and data-model.md Stock), copy `existing` reservations into a working dict (defaulting to `{}` when `None`, per data-model.md Reservation shape `dict[request_id, (sku, quantity)]`), and return the tuple `(remaining_stock, reservations, outcomes)` per contracts/api.md signature — without per-request logic yet (empty batch case, contracts/api.md guarantee 9, already works at this point)

**Checkpoint**: Function returns valid empty-batch results; caller inputs untouched.

---

## Phase 3: User Story 1 - Reserve items for a batch of requests (Priority: P1) 🎯 MVP

**Goal**: Convert available stock into reservations without overselling, reporting a per-request outcome.

**Independent Test**: Submit a batch against known starting stock; accepted requests reduce stock by exactly the requested amounts, rejected requests leave stock untouched, no SKU ever goes below zero (spec.md US1 Independent Test).

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T004 [P] [US1] Write tests for spec.md US1 acceptance scenarios 1–4 in `tests/test_reserve_batch.py`: basic reservation (stock 10, request 6 → `reserved`, remaining 4, reservation of 6 recorded); competing requests 7 then 5 (first `reserved`, second `insufficient_stock`, remaining 3, no negative stock per FR-003); zero stock (→ `insufficient_stock`, stock stays 0, no reservation); unknown SKU (→ `unknown_sku`, other requests unaffected)
- [ ] T005 [P] [US1] Write edge-case tests in `tests/test_reserve_batch.py` for spec.md edge cases: request for exactly full remaining stock succeeds leaving 0; empty batch returns stock, reservations, and zero outcomes unchanged

### Implementation for User Story 1

- [ ] T006 [US1] In `app.py`, implement per-request evaluation loop inside `reserve_batch` following data-model.md State Transitions order: validate request fields (`invalid_request` for missing/empty SKU or quantity that is zero/negative/non-integer, per data-model.md Reservation Request constraints), then `unknown_sku` if SKU absent from stock, then `already_handled` check (id present in reservations), then `insufficient_stock` if quantity > remaining stock (no partial reservation per FR-004), else `reserved` (deduct stock, record reservation). Implement status checks that affect stock first (`reserved`/`insufficient_stock`); `already_handled` full semantics land in US2
- [ ] T007 [US1] In `app.py`, ensure no-oversell invariant: after processing any batch, every SKU's remaining stock is ≥ 0 (FR-003, SC-001); a failing request never affects other requests in the batch (contracts/api.md guarantee 8)

**Checkpoint**: User Story 1 fully functional — run `python -m pytest tests/test_reserve_batch.py -v`; US1 tests pass.

---

## Phase 4: User Story 2 - Idempotent retry of already-handled requests (Priority: P2)

**Goal**: A retried request identifier never reserves twice; outcomes reflect already-handled state.

**Independent Test**: Process a batch, re-submit same identifiers; stock and reservations identical after both runs, retried ids report `already_handled` (spec.md US2 Independent Test).

### Tests for User Story 2

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T008 [P] [US2] Write tests in `tests/test_reserve_batch.py` for spec.md US2 acceptance scenarios 1–2: retried successful id R1 reserves nothing again (stock unchanged, reservation count per id still one per SC-002); mixed batch with retried R1 and new R2 (R1 `already_handled`, R2 `reserved`); retry via `existing` parameter (contracts/api.md guarantee 4: same result regardless of SKU/quantity in the retry, per spec.md edge case on identifier collision with different SKU/quantity)
- [ ] T009 [P] [US2] Write test in `tests/test_reserve_batch.py` for spec.md US2 acceptance scenario 3 and contracts/api.md guarantee 5: a request_id that previously failed (`insufficient_stock`) has no reservation and is re-evaluated normally against current stock on retry

### Implementation for User Story 2

- [ ] T010 [US2] In `app.py`, complete `already_handled` semantics: deduplication by request_id applies only to ids with a successful reservation (per data-model.md Outcome and spec.md Assumptions — failed ids are absent from the reservation map and re-evaluated); pre-existing reservations from `existing` participate in dedup while being preserved verbatim per FR-010 and contracts/api.md guarantee 10

**Checkpoint**: User Stories 1 AND 2 both work independently — full pytest run passes.

---

## Phase 5: User Story 3 - Receive complete results without input corruption (Priority: P3)

**Goal**: Complete ordered outcomes plus guaranteed non-mutation of caller inputs.

**Independent Test**: Deep-copy all inputs before the call, process a batch, verify returned structures match expected stock/reservations/outcomes while originals are byte-for-byte identical (spec.md US3 Independent Test).

### Tests for User Story 3

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T011 [P] [US3] Write tests in `tests/test_reserve_batch.py` for spec.md US3 acceptance scenarios: batch of N requests yields exactly N outcomes each pairing original request_id with a status in input order (FR-009, SC-003); deep-copy comparison proves `stock`, `requests`, and `existing` are unmodified after the call (FR-007, SC-004)
- [ ] T012 [P] [US3] Write test in `tests/test_reserve_batch.py` for contracts/api.md return-shape: `remaining_stock` includes all original SKUs with values ≥ 0; `reservations` combines pre-existing and new entries; status values limited to the five names in data-model.md Outcome (`reserved`, `insufficient_stock`, `already_handled`, `invalid_request`, `unknown_sku`)

### Implementation for User Story 3

- [ ] T013 [US3] In `app.py`, finalize result assembly: outcomes list built in input order pairing each request's original request_id with its status (FR-009); returned stock and reservations are fresh structures (copies of working state, never references to caller inputs) honoring FR-007; verify invalid-quantity and missing/empty-SKU requests yield `invalid_request` without affecting others per FR-008 and spec.md edge case on zero/negative quantities

**Checkpoint**: All user stories independently functional — full pytest run passes.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Validation and cross-story checks

- [ ] T014 [P] Document `reserve_batch` behavior in the `app.py` docstring to match contracts/api.md (signature, parameters, return value, status values, behavioral guarantees) — docstring/comment edits only during implementation phase; do not alter runtime behavior
- [ ] T015 Run quickstart.md validation: `python -c "from app import reserve_batch"` succeeds and `python -m pytest tests/ -v` passes all scenarios 1–10; confirm SC-005 performance informally (a batch of hundreds of requests across dozens of SKUs completes well under a second)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phase 3–5)**: All depend on Foundational completion; proceed in priority order P1 → P2 → P3 (all touch `app.py`, so sequential in practice)
- **Polish (Phase 6)**: Depends on all user stories complete

### User Story Dependencies

- **US1 (P1)**: Starts after Phase 2; no dependencies on other stories. US2's `already_handled` slot and US3's return-assembly slot are pre-positioned by the shared loop but only completed in their own phases
- **US2 (P2)**: Builds on the US1 loop (dedup check position already exists); independently testable via retry scenarios
- **US3 (P3)**: Builds on US1/US2 behavior; independently testable via purity/order tests

### Within Each User Story

- Tests written first and FAILING before implementation
- Implementation follows the data-model.md state-transition order
- Story complete before moving to next priority

### Parallel Opportunities

- Test tasks marked [P] within each story can be written in parallel (same file `tests/test_reserve_batch.py` — coordinate additions, but no dependency between them)
- Different user stories should be done sequentially here (single shared file `app.py`)

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: US1
4. **STOP and VALIDATE**: `python -m pytest tests/test_reserve_batch.py -v`
5. US1 alone delivers core no-oversell reservation value

### Incremental Delivery

1. Setup + Foundational → empty-batch contract works
2. Add US1 → no-oversell batch reservation (MVP!)
3. Add US2 → idempotent retries
4. Add US3 → completeness + input purity guarantees
5. Polish → quickstart validation, all 10 scenarios green

---

## Notes

- `app.py` MUST remain unchanged in this authoring session; all `app.py` tasks describe the later implementation session's work
- [P] tasks = no dependencies between them
- Every constrained field cited above resolves to data-model.md entities: Stock key/value, Reservation Request request_id/sku/quantity, Reservation request_id/sku/quantity, Outcome status
- Stop at any checkpoint to validate the story independently
