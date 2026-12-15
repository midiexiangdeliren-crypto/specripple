---
description: "Task list for feature implementation"
---

# Tasks: Exact Multi-Currency Money Support

**Input**: Design documents from `specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), contracts/money.md

**Tests**: Tests ARE included — the user requested test and implementation steps; plan.md names `tests/test_money.py` as the test target and spec success criteria are test-verified.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story. All changes land in `src/pricing/money.py` (single module) with tests in `tests/test_money.py`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm the existing single-module layout before any story work

- [x] T001 Verify existing module and tests are intact: `src/pricing/money.py` (existing `AmountError`, `exponent_of`, `parse_amount`, `format_amount`, `CURRENCY_EXPONENTS`) and `tests/test_money.py` run green with `pytest tests/test_money.py` before any change (baseline for FR-009 / SC-005)

**Checkpoint**: Baseline established; existing behaviour recorded.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared helpers required by all three user stories

- [x] T002 [P] Confirm `exponent_of(currency)` in `src/pricing/money.py` resolves minor-unit exponent via `CURRENCY_EXPONENTS` and raises `AmountError("unknown currency: ...")` for unknown codes (used by all stories per contracts/money.md); add no new public helpers beyond the contract

**Checkpoint**: Foundation ready — user story implementation can now begin.

---

## Phase 3: User Story 1 - Precise parsing without silent rounding (Priority: P1) 🎯 MVP

**Goal**: `parse_amount` preserves exact precision for valid decimal text and rejects over-precise input with a clear `AmountError`; no rounding flag offered (FR-001, FR-002, FR-009).

**Independent Test**: Parse amounts with varying decimal precision (`"12.34"` USD → `1234`, `"1234"` JPY → `1234`, `"12.345"` USD → `AmountError`); exact-precision inputs parse unchanged, over-precise inputs never silently round.

### Tests for User Story 1 (write FIRST, ensure they FAIL)

- [x] T003 [P] [US1] Add tests in `tests/test_money.py`: exact-precision parses unchanged per currency exponent (2-decimal USD `"12.34"` → `1234`; 0-decimal JPY `"1234"` → `1234`; 3-decimal target, e.g. KWD-style exponent, `"0.123"` → `123`) covering SC-001
- [x] T004 [P] [US1] Add tests in `tests/test_money.py`: over-precise input rejected with `AmountError` naming the input and currency exponent (`"12.345"` USD; 6 extra decimals `"12.345678"` USD per spec Edge Cases); assert no rounding flag/parameter exists on `parse_amount` (SC-002, FR-002)
- [x] T005 [P] [US1] Add regression tests in `tests/test_money.py`: all previously valid inputs parse identically after the change (`"12.34"`, `"12.00"`, `"0.01"`, malformed text still raises `AmountError`) per FR-009 and spec Edge Case on non-numeric input

### Implementation for User Story 1

- [x] T006 [US1] Modify `parse_amount` in `src/pricing/money.py`: parse plain decimal text exactly (string input only; binary floats are outside the contract), compare input decimal places to `exponent_of(currency)` (per contracts/money.md), raise `AmountError` identifying the over-precision when input has more decimals than the exponent; never round silently (FR-001, FR-002)
- [x] T007 [US1] Run `pytest tests/test_money.py` in `tests/`; confirm new US1 tests pass and ALL pre-existing tests pass unmodified (FR-009 / SC-005)

**Checkpoint**: User Story 1 fully functional and testable independently — MVP.

---

## Phase 4: User Story 2 - Weighted allocation of an amount (Priority: P2)

**Goal**: New `allocate(amount, weights, currency)` returns exact parts in minor units that sum exactly to the amount, distributing leftover minor units by largest-remainder with ties broken by input order (FR-003, FR-004, FR-005).

**Independent Test**: Allocate amounts over various weight sets and assert each part is a valid minor-unit value, `sum(parts) == amount`, proportions respect the weights, and invalid weights raise `AmountError`.

### Tests for User Story 2 (write FIRST, ensure they FAIL)

- [x] T008 [P] [US2] Add tests in `tests/test_money.py`: even split and exact-sum guarantee (`allocate(100, [1,1,2])` → `[25, 25, 50]`; parts sum to amount exactly across representative weight sets) per FR-003 / FR-004 / SC-003
- [x] T009 [P] [US2] Add tests in `tests/test_money.py`: largest-remainder distribution — `allocate(1, [1,1,1])` → `[1, 0, 0]` (tie broken by input order); a non-even case, e.g. `allocate(2, [1,1,1])`, distributes leftovers to the largest fractional remainders; all parts valid minor-unit values, none discarded (FR-004, spec acceptance 2)
- [x] T010 [P] [US2] Add tests in `tests/test_money.py`: invalid input rejection — empty weights, zero weight, negative weight, non-numeric weight each raise `AmountError`; edge cases: `allocate(0, [...])` → all-zero parts summing to 0; heavily skewed weights `1:1000000` never produce a part below the floor of its exact share (FR-005, spec Edge Cases)

### Implementation for User Story 2

- [x] T011 [US2] Implement `allocate(amount, weights, currency="USD")` in `src/pricing/money.py` per contracts/money.md: validate weights non-empty, all positive and numeric (else `AmountError`); compute exact shares `amount × weight_i / Σweights` in exact integer/Decimal arithmetic; floor each part in minor units; distribute leftover minor units one each to the largest fractional remainders with ties by original input order (FR-003, FR-004, FR-005)
- [x] T012 [US2] Run `pytest tests/test_money.py` in `tests/`; confirm new US2 tests pass and all prior tests (US1 + pre-existing) still pass (FR-009)

**Checkpoint**: User Stories 1 AND 2 both work independently.

---

## Phase 5: User Story 3 - Currency conversion at an explicit rate (Priority: P3)

**Goal**: New `convert(amount, rate, from_currency, to_currency)` converts at a caller-supplied rate, rounds once half-even to the target minor unit, passes through same-currency identity, and rejects invalid rates/currencies (FR-006, FR-007, FR-008, FR-011).

**Independent Test**: Convert amounts at known rates and assert the result is an exact minor-unit value in the target currency with half-even rounding applied; invalid rate or currency raises `AmountError`.

### Tests for User Story 3 (write FIRST, ensure they FAIL)

- [x] T013 [P] [US3] Add tests in `tests/test_money.py`: basic conversion — `convert(1000, 0.9, "USD", "EUR")` → `900`; result is minor units in the target currency; works for 0-decimal (JPY), 2-decimal (USD/EUR), and 3-decimal target currencies per FR-007 / SC-004
- [x] T014 [P] [US3] Add tests in `tests/test_money.py`: half-even rounding — `convert(1, 0.5, "USD", "EUR")` → `0` (exact .5 tie to even neighbor); a positive tie case rounds to the even neighbor; result rounded exactly once, honouring target exponent (FR-007, spec acceptance 2)
- [x] T015 [P] [US3] Add tests in `tests/test_money.py`: same-currency identity — `convert(1000, 2.0, "USD", "USD")` returns `1000` unchanged with rate validated but not applied; invalid input — rate `0`, negative rate, and unknown currency each raise `AmountError` (FR-008, FR-011, spec acceptance 3)

### Implementation for User Story 3

- [x] T016 [US3] Implement `convert(amount, rate, from_currency, to_currency)` in `src/pricing/money.py` per contracts/money.md: validate `rate > 0` and both currencies known via `exponent_of` (else `AmountError`); same-currency returns `amount` unchanged; otherwise compute exact product `amount × rate` in Decimal and quantize once with `ROUND_HALF_EVEN` to the target exponent (FR-006, FR-007, FR-008, FR-011, FR-010)
- [x] T017 [US3] Run `pytest tests/test_money.py` in `tests/`; confirm new US3 tests pass and all prior tests (US1, US2 + pre-existing) still pass (FR-009)

**Checkpoint**: All user stories independently functional.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Full-suite validation across all stories

- [x] T018 Run the full test suite (`pytest`) from the repository root; confirm 100% of pre-existing tests pass unmodified and every new behaviour test passes (SC-001..SC-005, FR-009, FR-010)
- [x] T019 Verify no external rate feeds, hidden state, or rounding-policy parameters were introduced in `src/pricing/money.py`; operations remain deterministic and side-effect free per contracts/money.md (FR-010)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Setup — blocks all user stories
- **User Stories (Phase 3-5)**: All depend on Foundational; US2 and US3 build on the exactness machinery but are independently testable; execute in priority order (US1 → US2 → US3)
- **Polish (Phase 6)**: Depends on all user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Phase 2 — no dependencies on other stories
- **User Story 2 (P2)**: Can start after Phase 2 — conceptually builds on US1's exactness guarantee but its tests and implementation are testable independently
- **User Story 3 (P3)**: Can start after Phase 2 — independent of US1/US2

### Within Each User Story

- Tests written first and confirmed FAILING before implementation
- Implementation follows tests in the same module (`src/pricing/money.py`)
- Run the suite at the end of each story before moving to the next

### Parallel Opportunities

- Test tasks within each story are marked [P] (all target different test cases in `tests/test_money.py` and can be written together)
- Because all implementation tasks touch the single module `src/pricing/money.py`, implementation tasks are NOT parallelizable across stories; execute sequentially T006 → T011 → T016

---

## Parallel Example: User Story 1

```text
# Write all US1 tests together:
Task: "T003 exact-precision parse tests in tests/test_money.py"
Task: "T004 over-precise rejection tests in tests/test_money.py"
Task: "T005 regression tests in tests/test_money.py"

# Then implement sequentially:
Task: "T006 modify parse_amount in src/pricing/money.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (baseline)
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: run `pytest tests/test_money.py` — exact parsing and over-precision rejection work alone
5. Ship if ready — exact parsing is independently valuable

### Incremental Delivery

1. Setup + Foundational → baseline ready
2. Add US1 (parsing) → validate → MVP
3. Add US2 (allocate) → validate → allocation delivered without breaking parsing
4. Add US3 (convert) → validate → full multi-currency story
5. Polish phase: full-suite regression

---

## Notes

- [P] tasks = different test cases / no dependencies
- [Story] label maps task to specific user story for traceability
- All implementation tasks target `src/pricing/money.py` per plan.md — single module, no new files in src
- Verify tests fail before implementing each story
- Stop at any checkpoint to validate the story independently
