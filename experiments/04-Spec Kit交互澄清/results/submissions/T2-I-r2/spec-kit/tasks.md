# Tasks: Discount Rules with Caps and Strict Application Order

**Input**: Design documents from `specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/discounts.md

**Tests**: Tests are explicitly requested (pytest; `tests/test_discounts.py` per plan.md). Test tasks are included per user story and written before implementation.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project (library)**: `src/pricing/`, `tests/` at repository root (per plan.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm existing structure and prepare for the feature change

- [X] T001 Verify `src/pricing/discounts.py` and `tests/test_discounts.py` exist and note the current `Rule`, `DiscountError`, and `apply_rules` signatures per `specs/001-feature/contracts/discounts.md`
- [X] T002 [P] Confirm integer minor-unit conventions from `src/pricing/money.py` and the Decimal/ROUND_HALF_UP approach from `specs/001-feature/research.md` (R-1) are available for use in `src/pricing/discounts.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core types and validation that ALL user stories depend on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Define/refresh the frozen dataclass `Rule` (fields `kind`, `value`, `cap`, `code`) and `class DiscountError(ValueError)` in `src/pricing/discounts.py` exactly per `specs/001-feature/contracts/discounts.md` Types section, with field constraints from `data-model.md` `Rule.kind` (must be `"percent"` or `"fixed"`), `Rule.value` (`Decimal`; percent 0–100 inclusive, fixed positive whole minor unit) and `Rule.cap` (`int | None`; ≥ 0, `None` = uncapped, 0 valid) enforced at application time in later tasks
- [X] T004 Implement up-front validation in `apply_rules` in `src/pricing/discounts.py`: reject a negative starting `amount` with `DiscountError` before any rule is applied, then validate every rule in one pass (unknown `kind`; percent `value` outside 0–100 inclusive; fixed `value` non-positive or not a whole minor unit; `cap` negative) raising `DiscountError` identifying the offending rule, per `specs/001-feature/research.md` (R-2) and `data-model.md` `Rule.value`/`Rule.cap` constraints; no partial application

**Checkpoint**: Types and rejection semantics ready — user story implementation can now begin

---

## Phase 3: User Story 1 - Apply a single capped discount rule (Priority: P1) 🎯 MVP

**Goal**: Apply one rule (percentage or fixed, capped or uncapped) to an amount and return the final amount plus that rule's reported discount, with the discount bounded by the cap and the remaining amount.

**Independent Test**: Apply one capped rule to a known amount (e.g. amount 10000 minor units, percent 20, cap 1000) and verify final amount 9000 and reported discount 1000.

### Tests for User Story 1 (write FIRST, ensure they FAIL before implementation)

- [X] T005 [P] [US1] Add unit tests for single-rule application in `tests/test_discounts.py`: cap-bound percent rule (amount 10000, 20%, cap 1000 → final 9000, discount 1000; US1.1), below-cap rule (20%, cap 5000 → 8000, discount 2000; US1.2), uncapped rule applies and reports full raw discount (US1.3), fixed-amount rule taken exactly, and edge cases: cap equal to raw discount applies in full, zero cap reports 0, discount bounded by remaining amount so the final amount never goes negative (per `specs/001-feature/quickstart.md` scenarios 1–3, 8)

### Implementation for User Story 1

- [X] T006 [US1] Implement single-rule application in `apply_rules` in `src/pricing/discounts.py`: for each rule compute the raw discount (percent: `Decimal(current) * value / 100` rounded HALF_UP to a whole minor unit at application time per FR-008 and `data-model.md` `Rule.value`; fixed: taken exactly as specified), then `discount = min(raw, cap if defined, current)` per `specs/001-feature/research.md` (R-3), subtract from the running amount, and record the `(code, discount)` pair
- [X] T007 [US1] Return the result tuple `(final_amount, [(code, discount), ...])` from `apply_rules` in `src/pricing/discounts.py` per `data-model.md` Application Result and the contract Returns section (final amount never negative; per-rule pairs in application order)
- [X] T008 [US1] Run `python -m pytest tests/test_discounts.py -v` and confirm all US1 tests pass with exact hand-computed values

**Checkpoint**: User Story 1 is fully functional and independently testable (MVP)

---

## Phase 4: User Story 2 - Apply multiple rules in strict order (Priority: P2)

**Goal**: Apply several rules strictly in supplied order, each acting on the amount remaining after prior rules, each still bounded by its own cap.

**Independent Test**: Apply A (percent 10, cap 500) then B (percent 10, no cap) to 10000 → discounts 500 and 950, final 8550.

### Tests for User Story 2 (write FIRST, ensure they FAIL before implementation)

- [X] T009 [P] [US2] Add unit tests for multi-rule ordering in `tests/test_discounts.py`: strict-order scenario (amount 10000, A percent 10 cap 500 then B percent 10 uncapped → discounts 500, 950; final 8550; US2.1), order sensitivity with the same rules reversed producing different per-rule discounts (US2.2, SC-003), empty rule list returns `(amount, [])` (US2.3), duplicate rules each applied at their position, and rounding propagation: a fractional percentage discount rounded HALF_UP feeds the running amount and subsequent rules (per `specs/001-feature/quickstart.md` scenarios 4–7)

### Implementation for User Story 2

- [X] T010 [US2] Implement strict in-order iteration over the rules list in `apply_rules` in `src/pricing/discounts.py` (FR-002): each rule computes against the current running amount, its rounded/bounded discount updates the running amount before the next rule, and duplicates are each applied at their position (per `specs/001-feature/research.md` R-4)
- [X] T011 [US2] Run `python -m pytest tests/test_discounts.py -v` and confirm US1 and US2 tests both pass, including order-sensitivity and rounding-propagation cases

**Checkpoint**: User Stories 1 AND 2 both work independently

---

## Phase 5: User Story 3 - Reject rules that cannot be applied as written (Priority: P3)

**Goal**: Every category of unappliable input is rejected as a whole with `DiscountError` identifying the offending rule — no silent skipping, no partial application.

**Independent Test**: Submit each invalid case (negative amount, negative rate, rate > 100, non-positive fixed, non-minor-unit fixed `Decimal("3.333")`, negative cap, unknown kind) and verify `DiscountError` with a clear indication of the failing rule.

### Tests for User Story 3 (write FIRST, ensure they FAIL before implementation)

- [X] T012 [P] [US3] Add rejection unit tests in `tests/test_discounts.py`: negative starting amount (US3/FR-001), negative percent rate, rate above 100 (clarification: reject with `DiscountError`), non-positive fixed amount, fixed amount not a whole minor unit e.g. `Decimal("3.333")` (clarification: no rounding of caller-supplied fixed amounts), negative cap, and unknown rule kind — each asserting `DiscountError` is raised and, where multiple rules are supplied, that the operation fails as a whole with no partial application (per `specs/001-feature/quickstart.md` scenario 9 and SC-002)

### Implementation for User Story 3

- [X] T013 [US3] Verify/complete the whole-operation rejection path in `apply_rules` in `src/pricing/discounts.py`: validation happens before any discount is applied so a `DiscountError` leaves the caller's state untouched, and error messages identify the offending rule (position and reason) per FR-005 and `specs/001-feature/research.md` (R-2); cover any rejection case not already handled by T004
- [X] T014 [US3] Run `python -m pytest tests/test_discounts.py -v` and confirm all rejection tests pass with zero cases of silent skipping or partial application (SC-002)

**Checkpoint**: All user stories are independently functional

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Final validation across all stories

- [X] T015 Run the full quickstart validation: `python -m pytest tests/test_discounts.py -v` from the repo root and verify every scenario in `specs/001-feature/quickstart.md` (1–9) passes with exact hand-computed values (SC-001 through SC-004)
- [X] T016 Review `src/pricing/discounts.py` for consistency with `specs/001-feature/contracts/discounts.md` (public API, error conditions, guarantees) and remove any dead code or unused imports introduced during the change

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phase 3–5)**: All depend on Phase 2 completion; may proceed in priority order (P1 → P2 → P3) or in parallel, since US2 and US3 build on the same `apply_rules` function in one file, sequential execution is recommended
- **Polish (Phase 6)**: Depends on all user stories being complete

### User Story Dependencies

- **US1 (P1)**: Starts after Phase 2 — no dependencies on other stories
- **US2 (P2)**: Extends the same `apply_rules` loop from US1; complete US1 first (same file, sequential)
- **US3 (P3)**: Completes the rejection semantics started in Phase 2 (T004); complete after US1/US2 so validation interacts correctly with applied rules

### Within Each User Story

- Tests written first and confirmed FAILING before implementation
- Implementation next, then run the test suite
- Story complete before moving to the next priority

### Parallel Opportunities

- T001 and T002 (Setup) can run in parallel
- T005, T009, T012 (test tasks for US1/US2/US3) touch the same file `tests/test_discounts.py` but are independent test groups — they may be written in any order or batched, though each group should be validated against its story's implementation before moving on

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Run `python -m pytest tests/test_discounts.py -v`; US1 scenarios pass exactly
5. Demo if ready — single capped-rule application is the core value

### Incremental Delivery

1. Setup + Foundational → types and rejection semantics ready
2. Add US1 → single-rule caps work (MVP!)
3. Add US2 → strict ordering and rounding propagation
4. Add US3 → full rejection coverage
5. Polish → quickstart end-to-end validation

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story is independently completable and testable
- All monetary math in integer minor units; percentage discounts rounded HALF_UP per rule at application time (FR-008)
- Constrained fields from `data-model.md` (`Rule.kind`, `Rule.value`, `Rule.cap`) are cited in T003, T004, and T006
- Verify tests fail before implementing; run `python -m pytest tests/test_discounts.py -v` at each story checkpoint
- Avoid: vague tasks, same-file conflicts, cross-story dependencies that break independence
