# Tasks: Minimum Stock Floors for Batch Reservation

**Input**: Design documents from `/specs/001-feature/` (plan.md, spec.md, research.md, data-model.md, contracts/api.md, quickstart.md) plus `/previous-spec/` for unchanged behaviour

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Included. plan.md designates `tests/test_reserve_batch.py` as the test location; quickstart.md defines validation scenarios 1–10 mapped to pytest; contracts/api.md is the amended contract each test asserts against.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Single-project layout per plan.md: `app.py` at repository root, `tests/` at repository root.

**Constraint**: This authoring session MUST leave `app.py` and existing tests unchanged; the tasks below describe what a later implementation session does.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Minimal initialization; the feature is an amendment to existing code

- [ ] T001 Verify `app.py` exposes `reserve_batch(stock, requests, existing=None)` and that `tests/test_reserve_batch.py` passes unmodified (`python -m pytest tests/ -v`) before any change — this run is the SC-009 compatibility baseline

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Signature and plumbing shared by all user stories

- [ ] T002 In `app.py`, extend the `reserve_batch` signature to `reserve_batch(stock, requests, existing=None, *, minimum_stock=None)` per contracts/api.md; validate the mapping up front before any request processing — every `minimum_stock` value must be a non-negative whole-unit integer (booleans rejected, per data-model.md Stock Floor field constraints and FR-015), raising `ValueError` on any violation with no outcomes and no state change; treat `None` and `{}` as no floors; do not mutate the caller's mapping (FR-018)

**Checkpoint**: Function accepts the new keyword-only option; invalid floor configurations fail fast; existing tests still pass unchanged.

---

## Phase 3: User Story 1 - Reserve stock while honoring per-SKU floors (Priority: P1) 🎯 MVP

**Goal**: Requests that would push a floored SKU's remaining stock below its floor are rejected with the existing `insufficient_stock` outcome; all others reserve normally.

**Independent Test**: Submit a batch with `minimum_stock` against known starting stock; no floored SKU ends below its floor, floor-breaching requests reserve nothing, unfloored SKUs behave exactly as before (spec.md US1 Independent Test).

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T003 [P] [US1] Write tests in `tests/test_reserve_batch.py` for spec.md US1 acceptance scenarios 1–3: within-floor reservation (stock 10, floor 3, request 6 → `reserved`, remaining 4); floor breach (request 8 → `insufficient_stock`, remaining 10, no reservation); competing requests 8 then 5 (first rejected, second `reserved`, remaining 5)
- [ ] T004 [P] [US1] Write tests in `tests/test_reserve_batch.py` for spec.md US1 scenarios 4–5 and edge cases: unfloored SKU drawable to zero; zero floor permits full depletion; floor equal to or above remaining stock locks the SKU (`insufficient_stock` for any positive request); inert floor entry for a SKU absent from stock (`unknown_sku` preserved); floor check never fires for requests already failing `invalid_request`/`unknown_sku`/`already_handled`

### Implementation for User Story 1

- [ ] T005 [US1] In `app.py`, extend the stock-sufficiency check inside the `reserve_batch` per-request loop so a request is rejected with the existing `INSUFFICIENT_STOCK` outcome when `working_stock[sku] - quantity < minimum_stock.get(sku, 0)` (data-model.md amended State Transitions; FR-012/FR-016 per research.md R2–R3 — equality with the floor is acceptable, going below is not), leaving evaluation order of all earlier checks unchanged

**Checkpoint**: User Story 1 fully functional — `python -m pytest tests/test_reserve_batch.py -v`; US1 tests pass; no floored SKU ends below its floor (SC-006).

---

## Phase 4: User Story 2 - Valid floors only (Priority: P2)

**Goal**: Invalid floor configuration is rejected up front; misconfigured calls cannot half-apply.

**Independent Test**: Call with floor mappings containing negative, fractional, boolean, and non-integer values; each call is rejected before any request is evaluated with zero side effects (spec.md US2 Independent Test).

### Tests for User Story 2

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T006 [P] [US2] Write tests in `tests/test_reserve_batch.py` for spec.md US2 acceptance scenarios: negative, fractional, non-integer, and boolean floor values each raise before processing (no outcomes, stock/reservations/inputs untouched, per FR-015 and SC-008); a mapping of all-valid values including 0 processes normally

### Implementation for User Story 2

- [ ] T007 [US2] In `app.py`, confirm/complete the up-front validation loop from T002 covers every floor value before session reconstruction or request processing (research.md R4), and that the error path leaves module-level session state and caller inputs untouched (extends existing FR-007 guarantee to the failure path)

**Checkpoint**: User Stories 1 AND 2 both work independently — full pytest run passes.

---

## Phase 5: User Story 3 - Optional by default (Priority: P3)

**Goal**: Omitting the option preserves the original API and behaviour exactly.

**Independent Test**: Run the original previous-spec batch scenarios without `minimum_stock` and verify results match the previously documented behaviour (spec.md US3 Independent Test).

### Tests for User Story 3

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T008 [P] [US3] Write tests in `tests/test_reserve_batch.py` for spec.md US3 acceptance scenarios: calls without `minimum_stock` and with `None`/`{}` produce outcomes, stock, and reservations identical to the documented original behaviour for representative original scenarios (spec scenario 1 of previous-spec, retry via `existing`, empty batch); verify `minimum_stock` is never mutated by any call (FR-018)

### Implementation for User Story 3

- [ ] T009 [US3] In `app.py`, verify the no-floor path is a strict no-op (research.md R6: with no floor the amended condition reduces to the original comparison) and update the `reserve_batch` docstring and module docstring in `app.py` to document `minimum_stock` per contracts/api.md (signature, floor semantics, up-front validation, floor-zero and absent-SKU rules) — docstring edits only, no runtime behaviour change

**Checkpoint**: All user stories independently functional — full pytest run passes.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Final validation of the amendment

- [ ] T010 Run quickstart.md validation: `python -c "from app import reserve_batch"` succeeds and `python -m pytest tests/ -v` passes — all previous-spec scenarios 1–10 unmodified (SC-009 baseline) plus floor scenarios 1–9; confirm existing performance is unaffected (the floor check adds one dict lookup per request, SC-005 still holds)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — establishes the SC-009 baseline before any edit
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phase 3–5)**: All depend on Foundational; proceed in priority order P1 → P2 → P3 (all touch `app.py`, so sequential in practice)
- **Polish (Phase 6)**: Depends on all user stories complete

### User Story Dependencies

- **US1 (P1)**: Starts after Phase 2; no dependencies on other stories
- **US2 (P2)**: Validation logic is pre-positioned by T002; US2 completes and verifies the failure path
- **US3 (P3)**: Builds on US1/US2; independently testable via omission/`None`/`{}` scenarios

### Parallel Opportunities

- Test tasks marked [P] within each story can be written in parallel (same file — coordinate additions; no inter-task dependency)
- Implementation tasks are sequential (single shared file `app.py`)

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1: baseline run
2. Phase 2: signature + validation plumbing
3. Phase 3: US1
4. **STOP and VALIDATE**: `python -m pytest tests/test_reserve_batch.py -v`

### Incremental Delivery

1. Setup + Foundational → new call form works, invalid floors fail fast
2. Add US1 → floors enforced (MVP!)
3. Add US2 → up-front validation verified
4. Add US3 → backward compatibility + docs
5. Polish → quickstart validation, all scenarios green

---

## Notes

- `app.py` and existing tests MUST remain unchanged in this authoring session; tasks describe the later implementation session's work
- Every constrained field cited above resolves to data-model.md: Stock Floor key/value, amended State Transitions, amended Outcome `insufficient_stock` conditions
- Stop at any checkpoint to validate the story independently
