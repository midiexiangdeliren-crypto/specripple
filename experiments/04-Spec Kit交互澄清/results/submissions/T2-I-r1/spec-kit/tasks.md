# Tasks: Discount Rules with Per-Rule Caps and Strict Application Order

**Input**: Design documents from `/specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required), contracts/discounts.md

**Tests**: Tests are explicitly requested — pytest unit tests under `tests/` are included per user story (TDD: write tests first, verify they FAIL, then implement).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story. All implementation work is confined to `src/pricing/discounts.py`; tasks within a story are therefore sequential unless noted.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Library (single package)**: `src/pricing/` at repository root, tests under `tests/`
- Target module: `src/pricing/discounts.py` (existing; defines `Rule`, `apply_rules`, `DiscountError`)
- Reference: `src/pricing/money.py` (minor-unit conventions, `ROUND_HALF_UP` precedent)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm existing structure and prepare the test file

- [x] T001 Verify existing module `src/pricing/discounts.py` (contains `Rule` dataclass, `apply_rules`, `DiscountError(ValueError)` per contracts/discounts.md) and confirm pytest runs against the `tests/` directory
- [x] T002 [P] Create test module `tests/test_discounts.py` with imports of `Rule`, `apply_rules`, `DiscountError` from `src/pricing/discounts.py` (empty for now; tests are added per story)

**Checkpoint**: Module and test scaffold in place

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core behavior shared by all user stories — baseline pass-through and result shape

- [x] T003 [US1-prereq] In `src/pricing/discounts.py`, ensure `apply_rules(amount, rules)` iterates `rules` in the exact supplied order without reordering, deduplicating, or filtering (FR-006), and returns `(final_amount, breakdown)` as `tuple[int, list[tuple[str, int]]]` where `breakdown` is a list of `(rule.code, contribution)` pairs in application order (FR-002, Application Result in plan.md Data Model)

**Checkpoint**: Result shape and ordering contract established; user story phases can begin

---

## Phase 3: User Story 1 - Apply a Single Discount Rule (Priority: P1) 🎯 MVP

**Goal**: Applying caller-supplied rules to an amount produces a correct final amount plus a per-rule discount breakdown (percent and fixed rules; empty rule set returns input unchanged).

**Independent Test**: Apply an order amount with one or more applicable rules; verify the returned final amount and per-rule breakdown are correct (spec.md US1 Independent Test).

### Tests for User Story 1 (write FIRST, verify FAIL)

- [x] T004 [P] [US1] Add unit tests in `tests/test_discounts.py` for US1 acceptance scenarios: one percent rule (10000, `percent 15%` → `(8500, [("P15", 1500)])`); one fixed rule (10000, `fixed 2500` → final 7500 with breakdown `[("F", 2500)]`); empty rule set (500, `[]` → `(500, [])`) per FR-001/FR-002/FR-010
- [x] T005 [P] [US1] Add unit test in `tests/test_discounts.py` for half-up rounding of percent discounts: 10033 with `percent 15%` → `(8528, [("P15", 1505)])` (1504.95 → 1505) per FR-012

### Implementation for User Story 1

- [x] T006 [US1] Implement rule calculation in `src/pricing/discounts.py`: for each rule, compute `percent` discount as `Decimal(remaining) * value / 100` rounded half-up to a whole minor unit immediately after initial calculation (FR-012, mirroring `src/pricing/money.py` ROUND_HALF_UP precedent), and `fixed` discount as `int(value)`; record `(rule.code, discount)` in the breakdown and subtract from `remaining` (depends on T003)
- [x] T007 [US1] Implement empty rule set handling in `src/pricing/discounts.py`: return `(amount, [])` unchanged (FR-010) (depends on T006)

**Checkpoint**: User Story 1 fully functional — final amount plus breakdown correct for percent/fixed/no rules; run `pytest tests/test_discounts.py` to validate

---

## Phase 4: User Story 2 - Per-Rule Caps Limit Each Rule's Discount (Priority: P2)

**Goal**: Each rule's contribution never exceeds its own cap (non-negative whole minor units); capped contributions are reflected in the breakdown; cap of 0 is valid and contributes 0.

**Independent Test**: Apply a single rule whose raw discount exceeds its cap; verify the contribution equals the cap and other amounts are unaffected (spec.md US2 Independent Test).

### Tests for User Story 2 (write FIRST, verify FAIL)

- [x] T008 [P] [US2] Add unit tests in `tests/test_discounts.py` for US2 acceptance scenarios: raw discount above cap (10000, `percent 50%` cap 3000 → `(7000, [("HALF", 3000)])`); raw discount below cap (cap has no effect); multiple rules each exceeding their own caps are independently limited per FR-003/FR-004
- [x] T009 [P] [US2] Add unit tests in `tests/test_discounts.py` for zero cap: 10000 with `percent 50%` cap 0 → `(10000, [("HALF", 0)])` — rule runs, contributes 0, appears in breakdown; NOT a rejection per FR-003 (edge case, spec.md)

### Implementation for User Story 2

- [x] T010 [US2] Implement cap enforcement in `src/pricing/discounts.py`: after initial calculation (and half-up rounding for percent), `discount = min(discount, cap)` when `cap is not None`; cap is always an int count of minor units for both percent and fixed rules (no percentage-denominated cap) (FR-003/FR-011, plan.md Key Design Decision 3); breakdown reports the capped contribution (depends on T006)

**Checkpoint**: User Stories 1 AND 2 both work independently; run `pytest tests/test_discounts.py`

---

## Phase 5: User Story 3 - Strict Application Order (Priority: P2)

**Goal**: Rules apply in the exact supplied order; each rule is evaluated against the amount remaining after previously applied rules; remaining amount reaching 0 stops application immediately (later rules unevaluated and absent from breakdown; not a rejection); final amount never negative.

**Independent Test**: Apply the same rule set in two different orders and verify results match order-specific expectations (spec.md US3 Independent Test).

### Tests for User Story 3 (write FIRST, verify FAIL)

- [x] T011 [P] [US3] Add unit tests in `tests/test_discounts.py` for US3 acceptance scenarios: same rule set supplied in two different orders yields order-specific results (e.g., two `fixed 2500` rules with codes A,B: 10000 → `(5000, [("A", 2500), ("B", 2500)])`); each rule's discount computed against post-previous-rules remaining amount, not the original amount, per FR-005/FR-006
- [x] T012 [P] [US3] Add unit tests in `tests/test_discounts.py` for early stop and zero floor: 300 with `fixed 200` then `fixed 200` → `(0, [("A", 200), ("B", 100)])` (remaining limit, final floored at 0 per FR-009); 300 with `fixed 200` then `fixed 100` then further rules → later rules omitted from breakdown after remaining hits 0 (early stop, not a rejection; spec.md clarifications)

### Implementation for User Story 3

- [x] T013 [US3] Implement remaining-amount sequencing in `src/pricing/discounts.py`: each rule's discount computed against `remaining`; if `discount > remaining`, limit contribution to `remaining` (step 4 of contracts/discounts.md algorithm); after recording the breakdown entry, if `remaining == 0` stop the loop immediately — later rules are neither evaluated nor reported, and this is NOT a rejection (FR-005/FR-009, plan.md Key Design Decisions 5–6) (depends on T006, T010)

**Checkpoint**: All application-order behavior correct; deterministic results (SC-003); run `pytest tests/test_discounts.py`

---

## Phase 6: User Story 4 - Reject Rules That Cannot Be Applied As Written (Priority: P3)

**Goal**: Any rule that cannot be applied exactly as written (invalid `kind`, undefined/negative `value`, invalid `cap`) triggers a visible rejection (`DiscountError`) with no priced result; no silent skip or reinterpretation.

**Independent Test**: Supply one valid rule and one inapplicable rule; verify the operation rejects the invalid rule rather than silently skipping it (spec.md US4 Independent Test).

### Tests for User Story 4 (write FIRST, verify FAIL)

- [x] T014 [P] [US4] Add unit tests in `tests/test_discounts.py` for US4 acceptance scenarios: `kind` not `"percent"`/`"fixed"` raises `DiscountError`; `value` undefined or negative (500 with `percent value=-10`) raises `DiscountError` with no result; `fixed` with non-whole minor-unit value raises `DiscountError` (FR-007/FR-008, contracts/discounts.md Validity)
- [x] T015 [P] [US4] Add unit tests in `tests/test_discounts.py` for cap validity: `cap=-1` raises `DiscountError`; non-int cap (float, `bool`) raises `DiscountError`; `cap=0` is valid and NOT a rejection (FR-003, contracts/discounts.md Validity)
- [x] T016 [P] [US4] Add unit test in `tests/test_discounts.py` for rejection visibility: rule set containing one valid rule followed by one invalid rule raises `DiscountError` (rule-by-rule validation in application order) and produces no priced result (FR-008)

### Implementation for User Story 4

- [x] T017 [US4] Implement application-time validation in `src/pricing/discounts.py`: before computing each rule (step 1 of contracts/discounts.md algorithm), validate `kind` is `"percent"` or `"fixed"`; `value` is defined and non-negative (percent: non-negative number, may exceed 100; fixed: non-negative whole minor units); `cap` when not `None` is a non-negative whole minor-unit `int` (`bool` not accepted); any violation raises `DiscountError` (FR-007/FR-008, plan.md Key Design Decision 2) (depends on T006)

**Checkpoint**: All user stories independently functional; run full `pytest tests/test_discounts.py`

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Verification across all stories

- [x] T018 Run the full contract examples table from `specs/001-feature/contracts/discounts.md` as unit tests in `tests/test_discounts.py` and confirm every row passes, including determinism (identical inputs → identical outputs, SC-003) and SC-001/SC-005 guarantees (every non-rejected invocation returns final amount plus breakdown)
- [x] T019 Run full test suite (`pytest`) and confirm all US1–US4 tests pass with no regressions in `src/pricing/money.py` behavior

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phases 3–6)**: Sequential by priority (P1 → P2 → P2 → P3) because all implementation is in the single file `src/pricing/discounts.py`; tests within a story are [P] (written in parallel before that story's implementation)
- **Polish (Phase 7)**: Depends on all user stories complete

### User Story Dependencies

- **US1 (P1)**: Core calculation — all other stories build on it
- **US2 (P2)**: Depends on US1 calculation (T006); independent of US3/US4
- **US3 (P2)**: Depends on US1 (T006) and US2 (T010) since cap limiting precedes remaining-amount limiting
- **US4 (P3)**: Depends on US1 (T006); validation happens before each rule's computation

### Within Each User Story

- Tests written first, verify FAIL before implementation
- Implementation in `src/pricing/discounts.py` (sequential — single file)
- Story complete before moving to next priority

### Parallel Opportunities

- Test tasks marked [P] within each story can be written in parallel (same file, independent test functions)
- No cross-file parallel implementation opportunities (single target module)

---

## Parallel Example: User Story 1

```bash
# Write all US1 tests together before implementing:
Task: "Unit tests for percent/fixed/empty scenarios in tests/test_discounts.py" (T004)
Task: "Unit test for half-up rounding in tests/test_discounts.py" (T005)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (result shape + strict ordering loop)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: `pytest tests/test_discounts.py` — percent/fixed/empty behavior correct

### Incremental Delivery

1. Setup + Foundational → contract established
2. US1 → core application working (MVP!)
3. US2 → caps enforced per rule
4. US3 → strict order + early stop + zero floor
5. US4 → rejection of inapplicable rules
6. Polish → full contract example verification

---

## Notes

- [P] tasks = independent test functions, no cross-task dependencies
- [Story] label maps task to specific user story for traceability
- All implementation tasks target `src/pricing/discounts.py` — do not modify `src/pricing/money.py` or the spec
- Follow contracts/discounts.md algorithm exactly (validate → calculate → round → cap → remaining limit → record → early stop)
- Verify tests fail before implementing; commit after each story checkpoint
