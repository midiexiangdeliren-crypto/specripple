---
description: "Task list for the feature implementation"
---

# Tasks: Correct Proration for Partial Billing Periods

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/proration.md, quickstart.md

**Tests**: Included — tests were explicitly requested (test-first per story).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project (library)**: `src/pricing/`, `tests/` at repository root (per plan.md Structure Decision)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm the existing structure the implementation relies on; no new modules.

- [X] T001 Verify existing module layout in src/pricing/proration.py and src/pricing/money.py (minor-unit integer convention, `ROUND_HALF_UP` reference); confirm `prorate` signature matches contracts/proration.md — do not change the signature
- [X] T002 [P] Create tests/ directory with empty `tests/test_proration.py` (pytest discovery confirmed via `python -m pytest tests -k prorate` collecting 0 tests)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared test scaffolding used by all user stories.

- [X] T003 Add shared pytest helpers/fixtures in tests/test_proration.py: `date` builders for periods and intervals, and a `round_half_up(price, billable_days, period_days)` reference helper using `Decimal` with `ROUND_HALF_UP` (per data-model.md Prorated Charge and research.md R3) used only to compute expected values in tests

**Checkpoint**: Test scaffolding ready — user story work can begin.

---

## Phase 3: User Story 1 - Prorated charge for a partial billing period (Priority: P1) 🎯 MVP

**Goal**: A partial billing period is charged proportionally by calendar days: `charge = round_half_up(price × billable_days / period_days)` with inclusive day counting.

**Independent Test**: Request a charge for an interval that starts or ends inside a known billing period and verify the amount equals the period price multiplied by the covered-day fraction (spec.md US1 Independent Test; quickstart.md scenarios 1–3, 9).

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T004 [P] [US1] Write unit tests in tests/test_proration.py for US1 acceptance scenarios: interval ending at period end (scenario 1), interval starting at period start (scenario 2), interval fully inside (scenario 3), exact period match → full price (scenario 4); inclusive boundary counting per FR-004 (single-day interval edge case); calendar lengths 28/30/31 days and leap-year February per FR-006 (quickstart.md scenario 9); hand-calculated expected values covering ≥10 date combinations per SC-001
- [X] T005 [P] [US1] Write unit tests in tests/test_proration.py for the rounding rule FR-007: exact one-step `ROUND_HALF_UP` to whole minor units returned as `int`, including a half-way case; assert no exceptions raised for valid inputs

### Implementation for User Story 1

- [X] T006 [US1] Implement core proration in src/pricing/proration.py::prorate: compute `period_days = (period_end - period_start).days + 1` and `billable_days` from the requested interval with inclusive counting (data-model.md Billing Period.period_days, Requested Interval derived fields); charge = `Decimal(price) × billable_days / period_days` quantized once with `ROUND_HALF_UP` to int minor units (data-model.md Prorated Charge; research.md R1, R3, R4) — depends on T004, T005 failing
- [X] T007 [US1] Run `python -m pytest tests -k prorate` and make all US1 tests pass (quickstart.md scenarios 1–3, 9, 10)

**Checkpoint**: User Story 1 is fully functional and testable independently — partial-period charges are correct.

---

## Phase 4: User Story 2 - Clamping of intervals outside the billing period (Priority: P2)

**Goal**: Intervals extending past period boundaries are clamped to the overlap; only overlapping days are billed.

**Independent Test**: Submit intervals extending past one or both boundaries of a known billing period and verify the charge is based only on overlapping days (spec.md US2 Independent Test; quickstart.md scenarios 4–5).

### Tests for User Story 2 ⚠️

- [X] T008 [P] [US2] Write unit tests in tests/test_proration.py for US2 acceptance scenarios: start before period start clamps to period start (scenario 1; quickstart.md scenario 4), end after period end clamps to period end (scenario 2), interval spanning several whole periods plus partial days charges only in-period days for the tested period (scenario 3), and clamp-both-ends → full price (quickstart.md scenario 5); assert FR-003 via invariant I2 (charge never exceeds `monthly`, out-of-bounds days never contribute)

### Implementation for User Story 2

- [X] T009 [US2] Implement clamping in src/pricing/proration.py::prorate: `billable_start = max(start, period_start)`, `billable_end = min(end, period_end)` before day counting, replacing any unclamped counting from T006 (data-model.md Requested Interval derived fields; research.md R2) — depends on T008 failing
- [X] T010 [US2] Run `python -m pytest tests -k prorate` and make all US1+US2 tests pass, including the sum invariant SC-003 / I1 (quickstart.md scenario 10)

**Checkpoint**: User Stories 1 AND 2 both work — out-of-bounds intervals are clamped or zero.

---

## Phase 5: User Story 3 - No charge for non-overlapping intervals (Priority: P3)

**Goal**: Intervals entirely outside the period (and invalid inverted intervals) produce a zero charge; no exceptions.

**Independent Test**: Submit an interval entirely outside a billing period and verify a zero charge results (spec.md US3 Independent Test; quickstart.md scenarios 6–8).

### Tests for User Story 3 ⚠️

- [X] T011 [P] [US3] Write unit tests in tests/test_proration.py for US3 acceptance scenarios: interval ending before period start → 0 (scenario 1; quickstart.md scenario 6), interval starting after period end → 0 (scenario 2; quickstart.md scenario 7); plus FR-008 edge cases: inverted interval (start > end) → 0 with no exception (quickstart.md scenario 8), zero period price → 0, degenerate period (`period_start == period_end`) → `monthly` only if that day is covered, and `period_start > period_end` → 0 (contracts/proration.md Rules table)

### Implementation for User Story 3

- [X] T012 [US3] Implement zero-charge paths in src/pricing/proration.py::prorate: return 0 when clamped days ≤ 0 (non-overlap, inverted interval per FR-008/FR-005), when price == 0, or when the period is invalid (`period_start > period_end`); ensure no exceptions are raised for any date inputs and `ProrationError` is retained but never raised (contracts/proration.md Rules; research.md R2, R5) — depends on T011 failing
- [X] T013 [US3] Run `python -m pytest tests -k prorate` and make all tests pass (quickstart.md scenarios 6–8)

**Checkpoint**: All user stories independently functional.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Full-suite validation against the design documents.

- [X] T014 Run the full quickstart.md validation: `python -m pytest tests -k prorate` — all 10 representative scenarios pass; every out-of-bounds case yields a clamped or zero charge (SC-002); sum invariant holds exactly (SC-003); 28/29/30/31-day and leap-year periods produce correct fractions (SC-004)
- [X] T015 Final review of src/pricing/proration.py against contracts/proration.md: signature unchanged, no exception paths for date inputs, single rounding step; confirm no changes to src/pricing/money.py or spec files

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phase 3→4→5)**: All depend on Foundational; sequential in priority order because all stories modify the same function (`src/pricing/proration.py::prorate`) — no [P] across story implementations
- **Polish (Phase 6)**: Depends on all user stories complete

### User Story Dependencies

- **US1 (P1)**: Core calculation; must be first — US2 and US3 modify the same function
- **US2 (P2)**: Depends on US1's day-counting (T006); adds clamping before counting
- **US3 (P3)**: Depends on US1+US2 counting/clamping; adds zero-charge guard paths

### Within Each User Story

- Tests first, verify they FAIL, then implement, then verify they pass

### Parallel Opportunities

- T001/T002 (Setup) and T004/T005/T008/T011 (test tasks, all in tests/test_proration.py but independent cases) can be written in parallel
- Cross-story implementation tasks are NOT parallelizable (same file/function)

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: US1 (correct proportional charge)
4. **STOP and VALIDATE**: run quickstart scenarios 1–3, 9, 10

### Incremental Delivery

1. US1 → validate → US2 (clamping) → validate → US3 (zero-charge paths) → validate
2. Polish: full quickstart run + contract review

---

## Notes

- [P] tasks = independent work items (test files/cases)
- [Story] label maps task to specific user story for traceability
- Verify tests fail before implementing each story
- Stop at any checkpoint to validate the story independently
- Constrained-field citations: Billing Period.period_start/period_end/price and Requested Interval.start/end (data-model.md) are cited in T006/T009; Prorated Charge rounding rule cited in T006
