# Tasks: Exact Multi-Currency Money Operations

**Input**: Design documents from `specs/001-feature/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/money-operations.md, quickstart.md

**Tests**: Test tasks are included per user story, derived from the spec's acceptance scenarios and `quickstart.md` validation scenarios. The adapter executes tests; no test framework setup is needed beyond pytest-style tests.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Single project: `src/pricing/money.py` at repository root (per plan.md Structure Decision — single-module library change)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify existing module surface before any changes

- [X] T001 Confirm `src/pricing/money.py` exposes the existing public surface unchanged: `parse_amount`, `format_amount`, `exponent_of`, `AmountError` (per contracts/money-operations.md); record current `parse_amount` behaviour for valid inputs (`"12.34"` USD → 1234, `"100"` JPY → 100, `"1.234"` KWD → 1234, `"1.200"` KWD → 1200, non-numeric → AmountError) as the regression baseline

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Baseline tests protecting existing behaviour; must pass before any story work

- [X] T002 [P] Write regression tests in `tests/test_money_baseline.py` covering existing valid-input parsing (`"12.34"` USD → 1234, `"100"` JPY → 100, `"1.234"` KWD → 1234), non-numeric rejection (AmountError), unknown-currency rejection via `exponent_of` (AmountError), and `format_amount` round-trip for valid amounts (FR-002, SC-003)
- [X] T003 Run baseline tests in `tests/test_money_baseline.py` against the unmodified module and confirm they pass (regression guard for SC-003)

**Checkpoint**: Existing behaviour captured — user story work can begin

---

## Phase 3: User Story 1 - Reject Over-Precise Parsed Amounts (Priority: P1) 🎯 MVP

**Goal**: `parse_amount` rejects input more precise than the currency exponent with `AmountError`; no silent rounding; valid-input behaviour unchanged.

**Independent Test**: Call `parse_amount("1.005", "USD")` and verify an explicit `AmountError` (not a rounded value); verify `"12.34"` USD, `"100"` JPY, `"1.234"` KWD still parse exactly as before.

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T004 [P] [US1] Write tests in `tests/test_parse_strict.py`: over-precise input rejected — `parse_amount("1.005", "USD")`, `parse_amount("100.7", "JPY")`, `parse_amount("0.001", "USD")` each raise `AmountError` (spec US1 scenarios 1/3; data-model.md `Amount.minor` exactness invariant); trailing zeros accepted — `parse_amount("1.200", "KWD") == 1200` (spec edge case; data-model.md parse_amount normalisation); non-numeric `parse_amount("abc", "USD")` raises `AmountError` (spec US1 scenario 5)
- [X] T005 Run tests in `tests/test_parse_strict.py` and confirm over-precision tests FAIL against the current implementation

### Implementation for User Story 1

- [X] T006 [US1] Implement strict precision check in `parse_amount` in `src/pricing/money.py`: parse with `Decimal`, normalize (drop trailing zeros via `Decimal.normalize()`), reject when the normalized exponent is more negative than the currency exponent from `exponent_of` — raise `AmountError` with a clear message; no rounding option (FR-001; research.md D1/D2; data-model.md parse_amount invariant)
- [X] T007 [US1] Verify preserved behaviour in `src/pricing/money.py`: valid inputs (`"12.34"` USD, `"100"` JPY, `"1.234"` KWD, `"1.200"` KWD) and non-numeric errors unchanged (FR-002; data-model.md `Amount.currency` validation unchanged)

**Checkpoint**: User Story 1 fully functional — over-precise input rejected, all baseline tests (T002) still pass

---

## Phase 4: User Story 2 - Allocate an Amount Across Weights (Priority: P2)

**Goal**: New `allocate(minor, weights)` splits an amount across positive weights using the largest-remainder rule; parts are whole minor units and sum exactly to the input (including negative amounts).

**Independent Test**: Call `allocate(100, [1, 1, 1])` and verify parts `[34, 33, 33]`, each an integer, summing exactly to 100.

### Tests for User Story 2

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T008 [P] [US2] Write tests in `tests/test_allocate.py`: `allocate(100, [1,1,1]) == [34, 33, 33]` (largest-remainder, earliest-index tie break — spec US2 scenario 1, FR-006); `allocate(90, [1,2]) == [30, 60]` (exact split — spec US2 scenario 2); `allocate(1, [1,1,1]) == [1, 0, 0]` (all-fractional edge case); `allocate(0, [1,2]) == [0, 0]` (zero amount); `allocate(-100, [1,1,1]) == [-34, -33, -33]` (FR-006a; data-model.md allocate examples); `allocate(50, [7]) == [50]` (single weight — spec US2 scenario 4); conservation assertion `sum(parts) == minor` for all cases (FR-004)
- [X] T009 [P] [US2] Write rejection tests in `tests/test_allocate.py`: `allocate(10, [])`, `allocate(10, [1, 0, 1])`, `allocate(10, [1, -2])` each raise `AmountError` (FR-007; data-model.md Weight set validation)
- [X] T010 Run tests in `tests/test_allocate.py` and confirm they FAIL (function does not exist yet)

### Implementation for User Story 2

- [X] T011 [US2] Implement `allocate(minor, weights) -> list[int]` in `src/pricing/money.py`: validate weights non-empty and every `w_i > 0` else `AmountError` (FR-007); split `abs(minor)` with pure-integer largest-remainder (`divmod` on `amount * w_i` and `total_w`, leftover units to largest fractional remainders, ties by earliest index — research.md D3); negate every part when `minor < 0` (FR-003, FR-004, FR-005, FR-006, FR-006a; contracts/money-operations.md allocate)

**Checkpoint**: User Story 2 fully functional and independently testable; baseline tests still pass

---

## Phase 5: User Story 3 - Convert Between Currencies at a Given Rate (Priority: P3)

**Goal**: New `convert(minor, rate, from_currency, to_currency)` converts at a caller-supplied positive rate, rounds exactly once with round-half-even, returns target-currency minor units.

**Independent Test**: Call `convert(1234, 0.5, "USD", "EUR")` and verify `617`; call `convert(1001, 0.5, "USD", "EUR")` and verify `500` (half-even tie).

### Tests for User Story 3

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T012 [P] [US3] Write tests in `tests/test_convert.py`: `convert(1234, 0.5, "USD", "EUR") == 617` (exact — spec US3 scenario 1); `convert(1001, 0.5, "USD", "EUR") == 500` (500.5 ties to even — spec US3 scenario 2, FR-010); `convert(100, Decimal("1"), "USD", "USD") == 100` (same-currency edge case; data-model.md convert examples)
- [X] T013 [P] [US3] Write rejection tests in `tests/test_convert.py`: `convert(100, 0, "USD", "EUR")` and `convert(100, -0.5, "USD", "EUR")` raise `AmountError` (FR-008a — spec US3 scenario 4); `convert(100, 0.5, "USD", "XYZ")` raises `AmountError` (FR-011 — spec US3 scenario 3)
- [X] T014 Run tests in `tests/test_convert.py` and confirm they FAIL (function does not exist yet)

### Implementation for User Story 3

- [X] T015 [US3] Implement `convert(minor, rate, from_currency, to_currency) -> int` in `src/pricing/money.py`: validate rate strictly positive else `AmountError` (FR-008a); look up both exponents via `exponent_of` (unknown codes → AmountError, FR-011); compute exact value `minor / 10^src_exp * rate * 10^tgt_exp` as a single Decimal expression inside a `localcontext` sufficient for exactness, then one `quantize` with `ROUND_HALF_EVEN` to the target exponent (FR-008, FR-009, FR-010; research.md D4/D5/D6; data-model.md Rate and convert invariants)

**Checkpoint**: All user stories independently functional

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: End-to-end validation across all stories

- [X] T016 Run the full quickstart validation from `specs/001-feature/quickstart.md` (all three sections: parse rejection/preservation, allocation, conversion) against `src/pricing/money.py` and confirm every assertion passes (SC-001, SC-002, SC-004)
- [X] T017 Run the full test suite (`tests/test_money_baseline.py`, `tests/test_parse_strict.py`, `tests/test_allocate.py`, `tests/test_convert.py`) and confirm zero regressions (SC-003)
- [X] T018 Verify FR-012 in `src/pricing/money.py`: existing public functions (`parse_amount` signature, `format_amount`, `exponent_of`, `AmountError`) unchanged; all new operations (`allocate`, `convert`) live in the same module

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on T001 — BLOCKS all user stories (regression guard must exist first)
- **User Stories (Phase 3-5)**: All depend on Phase 2 completion; recommended order P1 → P2 → P3 (US3 builds on the same exactness foundations)
- **Polish (Phase 6)**: Depends on all user stories complete

### User Story Dependencies

- **US1 (P1)**: After Phase 2 — independent of US2/US3
- **US2 (P2)**: After Phase 2 — independent of US1/US3 (integer-only logic; no dependency on parse changes)
- **US3 (P3)**: After Phase 2 — independent of US1/US2 (uses existing `exponent_of`)

### Within Each User Story

- Tests written first, confirmed FAILING, then implementation
- Implementation before checkpoint validation
- Baseline tests (T002) re-run after each story's implementation

### Parallel Opportunities

- T002 can be written in parallel with nothing (it is the guard); T004, T008/T009, T012/T013 test files are independent of each other
- US1, US2, US3 could each be implemented in parallel (different concerns in the same module — coordinate edits to `src/pricing/money.py` to avoid conflicts; strictly sequential is safest in a single-module change)

---

## Parallel Example: User Story 2

```bash
# Launch both test-writing tasks for User Story 2 together:
Task: "Write tests in tests/test_allocate.py (T008)"
Task: "Write rejection tests in tests/test_allocate.py (T009)"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001)
2. Complete Phase 2: Foundational regression guard (T002-T003)
3. Complete Phase 3: US1 strict parsing (T004-T007)
4. **STOP and VALIDATE**: run T002 + T004 tests independently

### Incremental Delivery

1. Setup + Foundational → regression guard ready
2. US1 → over-precise parsing rejected (MVP — core exactness guarantee)
3. US2 → allocate available
4. US3 → convert available
5. Phase 6 → full quickstart + suite validation

---

## Notes

- All implementation tasks touch only `src/pricing/money.py` (FR-012, plan.md Structure Decision); tasks are ordered sequentially for that reason even where logically parallel
- No floats for money math: integer arithmetic for allocate (research.md D3), Decimal for convert (research.md D4)
- Error type is always `AmountError`; existing error messages unchanged (contracts/money-operations.md invariants)
- Commit after each task or logical group
- Stop at any checkpoint to validate a story independently
