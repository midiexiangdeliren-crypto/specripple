# Tasks: Correct Proration for Partial Billing Periods

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/prorate-api.md, quickstart.md

**Tests**: Tests are explicitly requested for this run — each user story phase includes test-first tasks (written to FAIL, then implemented).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project (library)**: `src/pricing/`, `tests/` at repository root
- All changes confined to `src/pricing/proration.py` and `tests/test_proration.py`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm existing structure; no new modules or packages are created

- [x] T001 Verify `src/pricing/proration.py` exposes `ProrationError(ValueError)` and `prorate(monthly: int, start: date, end: date, period_start: date, period_end: date) -> int` matching the signature in `contracts/prorate-api.md`, and `tests/test_proration.py` runs with `python -m pytest tests/test_proration.py -v`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared validation and day-count semantics required by all user stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T002 In `src/pricing/proration.py`, add input validation inside `prorate()` before any arithmetic: raise `ProrationError` with a descriptive message when `period_end <= period_start` (reversed period — data-model.md `BillingPeriod.period_end`/`period_start` validation; covers FR-006 and FR-009) and when `end < start` (reversed interval — data-model.md `RequestedInterval.end`/`start` validation; FR-007, raised even though clamping would hide it), following the order in research.md R-3
- [x] T003 In `src/pricing/proration.py`, implement half-open `[start, end)` day counting: `total_days = (period_end - period_start).days` (data-model.md `BillingPeriod` derived `total_days`) and clamping `clamp_start = max(start, period_start)`, `clamp_end = min(end, period_end)` with `chargeable_days = max((clamp_end - clamp_start).days, 0)` (data-model.md `RequestedInterval` derived clamped range; research.md R-1, R-2)
- [x] T004 In `src/pricing/proration.py`, keep the existing Decimal `ROUND_HALF_UP` quantization to whole units for `prorated = monthly × chargeable_days ÷ total_days` (data-model.md `MonthlyAmount` derived `prorated`; research.md R-4, R-5 — no explicit cap needed since clamping bounds `chargeable_days <= total_days`)

**Checkpoint**: Foundation ready — `prorate()` validates input, clamps, counts half-open days, and rounds half-up; user stories now add behavior incrementally

---

## Phase 3: User Story 1 - Prorate a fully contained partial interval (Priority: P1) 🎯 MVP

**Goal**: A contained interval returns monthly × (interval days ÷ period days), rounded half-up to the nearest whole unit

**Independent Test**: Request a contained interval against a known period (e.g., 10 of 30 days of 300) and verify the returned amount equals 100

### Tests for User Story 1 (write FIRST, ensure they FAIL) ⚠️

- [x] T005 [P] [US1] Add failing test for a 10-day interval inside a 30-day period returning one third of the monthly amount (300 → 100) in `tests/test_proration.py::test_contained_interval_fraction` (spec US1 scenario 1)
- [x] T006 [P] [US1] Add failing tests verifying half-open day counting: an interval ending exactly on the period's last covered day charges only its counted days (e.g., Jan 1–Jan 16 of Jan 1–Feb 1 of 3100 → 1500 stays correct), and calendar lengths 28–31 each use their true length in `tests/test_proration.py::test_month_length_day_counts` (FR-002, SC-001)

### Implementation for User Story 1

- [x] T007 [US1] Complete `prorate()` in `src/pricing/proration.py` so fully contained intervals return `round_half_up(monthly × chargeable_days ÷ total_days)` using the foundation from Phase 2 (FR-001, FR-005; depends on T002–T004)

**Checkpoint**: User Story 1 is fully functional — contained intervals prorate correctly and independently

---

## Phase 4: User Story 2 - Clamp intervals that extend beyond the billing period (Priority: P2)

**Goal**: Intervals overhanging the period on one or both sides are charged only for the overlapping days, capped at the full monthly amount

**Independent Test**: Submit intervals that overhang the period start, end, or both; the charge equals the charge for the clamped interval (enclosing interval → full monthly amount)

### Tests for User Story 2 (write FIRST, ensure they FAIL) ⚠️

- [x] T008 [P] [US2] Add failing test for an interval starting before period start and ending inside the period, verifying the charge covers only period-start→interval-end days in `tests/test_proration.py::test_clamp_start_before_period` (spec US2 scenario 1)
- [x] T009 [P] [US2] Add failing test for an interval starting inside the period and ending after period end, verifying the charge covers only interval-start→period-end days in `tests/test_proration.py::test_clamp_end_after_period` (spec US2 scenario 2)
- [x] T010 [P] [US2] Add failing test for an interval completely enclosing the billing period returning exactly the full monthly amount in `tests/test_proration.py::test_enclosing_interval_full_amount` (spec US2 scenario 3; FR-004, SC-004)

### Implementation for User Story 2

- [x] T011 [US2] Verify clamping in `src/pricing/proration.py` charges only `max(start, period_start)` to `min(end, period_end)` overlap days per the Phase 2 clamp (T003); adjust only if T008–T010 reveal a gap (FR-003; depends on T008–T010)

**Checkpoint**: User Stories 1 AND 2 both work — clamped and enclosed intervals produce correct, capped charges

---

## Phase 5: User Story 3 - Reject invalid inputs with clear errors (Priority: P3)

**Goal**: Reversed or zero-length periods and reversed intervals raise a descriptive `ProrationError`; no amount is produced

**Independent Test**: Submit reversed or degenerate boundaries and verify `ProrationError` is raised with a descriptive message

### Tests for User Story 3 (write FIRST, ensure they FAIL) ⚠️

- [x] T012 [P] [US3] Add failing tests raising `ProrationError` for a reversed period (`period_end < period_start`) and a zero-length period (`period_end == period_start`) in `tests/test_proration.py::test_invalid_period_errors` (FR-006, FR-009; spec US3 scenario 1)
- [x] T013 [P] [US3] Add failing test raising `ProrationError` for a reversed requested interval (`end < start`) even though clamping would hide it, in `tests/test_proration.py::test_reversed_interval_error` (FR-007; spec US3 scenario 2)

### Implementation for User Story 3

- [x] T014 [US3] Confirm the validation added in T002 raises `ProrationError` with distinct descriptive messages for the three invalid cases and that no amount is returned (SC-003; depends on T012, T013)

**Checkpoint**: All user stories independently functional — valid inputs compute, invalid inputs error

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Edge cases and final validation affecting multiple stories

- [x] T015 [P] Add edge-case tests in `tests/test_proration.py::test_zero_overlap_returns_zero`: zero-overlap intervals (start on/after period end, end on/before period start) and boundary-touching intervals (`end == period_start`, `start == period_end`) return 0, not an error (FR-008)
- [x] T016 [P] Add edge-case test in `tests/test_proration.py::test_zero_length_interval_zero_charge`: a zero-length interval (`start == end`) inside the period returns 0 (data-model.md `RequestedInterval` validation allows `end == start`)
- [x] T017 Run the full suite `python -m pytest tests/test_proration.py -v` and the manual REPL checks in `specs/001-feature/quickstart.md`; confirm all pass and results match `contracts/prorate-api.md` behavioral examples

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 — BLOCKS all user stories (T002–T004 sequential, same file)
- **User Stories (Phase 3–5)**: All depend on Phase 2; stories proceed in priority order (P1 → P2 → P3); each touches the same two files, so run sequentially
- **Polish (Phase 6)**: Depends on all user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Starts after Phase 2 — no dependencies on other stories
- **User Story 2 (P2)**: Starts after Phase 2 — clamping comes from T003; verify, don't re-implement
- **User Story 3 (P3)**: Starts after Phase 2 — validation comes from T002; confirm with new tests

### Within Each User Story

- Tests written FIRST, confirmed FAILING before the implementation task
- Implementation task follows its story's tests
- Story complete before moving to the next priority

### Parallel Opportunities

- Test tasks within a story marked [P] can be written together (different test functions, same file — write in one pass, run together)
- Different user stories are sequential here because they share `src/pricing/proration.py` and `tests/test_proration.py`; the [P] markers apply only within a story

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: `python -m pytest tests/test_proration.py -v` — contained-interval tests pass
5. Demo if ready

### Incremental Delivery

1. Setup + Foundational → validation, clamping, rounding in place
2. Add User Story 1 → test contained fractions → MVP
3. Add User Story 2 → verify clamping/enclosing charges
4. Add User Story 3 → confirm error behavior
5. Polish → zero-overlap/zero-length edge cases → full quickstart validation

---

## Notes

- [P] tasks = different test functions, no cross-task dependencies
- [Story] label maps tasks to user stories for traceability
- Verify tests fail before implementing
- Stop at any checkpoint to validate a story independently
- Do not modify `src/pricing/money.py` (read-only round-half-up reference)
