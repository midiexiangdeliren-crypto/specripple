# Feature Specification: Discount Rules with Caps and Strict Application Order

**Feature Branch**: `001-feature`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Support discount rules with per-rule caps and strict application order in src/pricing/discounts.py. apply_rules must return the final amount and the per-rule discounts, and must reject rules that cannot be applied as written."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Apply a single capped discount rule (Priority: P1)

A pricing caller submits a purchase amount together with a set of discount rules. Each rule may carry a cap — the maximum amount it is allowed to discount. When a rule is applied, the discount taken is never larger than the rule's cap, nor larger than the amount still available to discount.

**Why this priority**: Applying one rule correctly with its cap is the core value of the feature; without it nothing else works.

**Independent Test**: Apply one capped rule to a known amount and verify the resulting amount and the reported per-rule discount.

**Acceptance Scenarios**:

1. **Given** a purchase amount of 100.00 and one rule offering a 20% discount with a cap of 10.00, **When** the rules are applied, **Then** the final amount is 90.00 and the rule's reported discount is 10.00 (cap-bound, not 20.00).
2. **Given** a purchase amount of 100.00 and one rule offering a 20% discount with a cap of 50.00, **When** the rules are applied, **Then** the final amount is 80.00 and the rule's reported discount is 20.00 (raw discount, below cap).
3. **Given** a rule with no cap specified, **When** the rules are applied, **Then** the full raw discount is applied and reported.

---

### User Story 2 - Apply multiple rules in strict order (Priority: P2)

When several rules are provided, they are applied strictly in the order given. Each rule computes its discount against the amount remaining after the previous rules have been applied, and each rule's own cap still bounds its discount.

**Why this priority**: Ordering determines the final price whenever more than one rule applies; callers rely on deterministic, predictable results.

**Independent Test**: Apply a fixed sequence of two or more capped rules and verify both the final amount and each rule's reported discount against hand-computed values.

**Acceptance Scenarios**:

1. **Given** amount 100.00, rule A (10% off, cap 5.00) followed by rule B (10% off, no cap), **When** the rules are applied, **Then** rule A takes 5.00 (capped), leaving 95.00; rule B takes 9.50; the final amount is 85.50 and the reported per-rule discounts are 5.00 and 9.50.
2. **Given** the same rules supplied in the reverse order, **When** the rules are applied, **Then** the per-rule discounts and final amount differ accordingly, reflecting the strict supplied order.
3. **Given** an empty set of rules, **When** the rules are applied, **Then** the final amount equals the original amount and no per-rule discounts are reported.

---

### User Story 3 - Reject rules that cannot be applied as written (Priority: P3)

If any rule is malformed or cannot be applied as written (for example, an invalid or non-positive rate, a negative cap, or a rule whose definition is internally inconsistent), the whole operation rejects it rather than silently skipping or partially applying it.

**Why this priority**: Correct rejection protects pricing integrity, but the system remains usable once valid inputs are supplied.

**Independent Test**: Submit each category of unappliable rule and verify the operation is rejected with a clear indication of which rule failed and why.

**Acceptance Scenarios**:

1. **Given** a rule with a negative discount rate, **When** the rules are applied, **Then** the operation is rejected with an indication of the offending rule.
2. **Given** a rule with a negative cap, **When** the rules are applied, **Then** the operation is rejected.
3. **Given** a rule whose discount computation cannot be performed as written (e.g., the cap cannot be evaluated against the amount), **When** the rules are applied, **Then** the operation is rejected rather than guessing a value.

---

### Edge Cases

- What happens when a rule's raw discount exceeds the amount remaining after earlier rules? The discount is bounded by the remaining amount (a discount never drives the amount negative).
- What happens when a cap is exactly equal to the raw discount? The full raw discount is applied and reported.
- What happens when a cap is zero? The rule contributes a discount of zero and is reported as such (it is well-formed, only ineffective).
- What happens when duplicate rules appear in the list? Each occurrence is applied in its position, in order.
- What rounding, if any, applies to fractional discounts? Each percentage discount is rounded half up to a whole minor unit (2 decimal places) at the time the rule is applied, before it is passed to the next rule.

## Clarifications

### Session 2026-12-05

- Q: When a computed discount results in a fractional monetary value, how should the result be rounded and at what precision? → A: Round each percentage discount half up to a whole minor unit (2 decimal places), applied per-rule at application time; the rounded value feeds the running amount and subsequent rules.
- Q: How is each rule's discount value expressed — as a percentage rate, a fixed amount, or both? → A: Both are supported; each rule declares its type — a percentage rate applied to the current amount, or a fixed amount subtracted from the current amount.
- Q: Should a percentage rate above 100% be rejected as unappliable, or allowed and simply bounded by the remaining amount? → A: Reject an evaluated percentage rate above 100% with DiscountError; the allowed range is 0 through 100 inclusive.
- Q: What should happen when the initial purchase amount itself is negative? → A: Reject a negative starting amount with DiscountError.
- Q: How should a fixed-amount discount that is not a whole minor unit (e.g., 3.333) be handled, given FR-008 requires fixed amounts to be whole minor units? → A: Reject a fixed discount that is not a whole number of minor units with DiscountError (no rounding is applied to caller-supplied fixed amounts).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST apply a list of discount rules to a purchase amount, producing a final amount after all discounts. The purchase amount MUST be non-negative; a negative starting amount MUST be rejected with DiscountError before any rule is applied.
- **FR-002**: The system MUST apply rules strictly in the order they are supplied, with each rule acting on the amount remaining after prior rules.
- **FR-003**: The system MUST bound each rule's discount by that rule's cap when a cap is defined, and the applied discount MUST NOT exceed the cap or the remaining amount.
- **FR-004**: The system MUST return, alongside the final amount, the discount contributed by each rule in application order.
- **FR-005**: The system MUST reject a rule that cannot be applied as written (invalid discount value for its declared type — a percentage rate outside the allowed range of 0 through 100 inclusive, a non-positive fixed amount, or a fixed amount that is not a whole minor unit, an invalid cap, or internally inconsistent definition) instead of skipping or partially applying it.
- **FR-006**: The system MUST support rules without a cap, applying the full raw discount subject only to the remaining amount.
- **FR-007**: The system MUST NOT reduce the final amount below zero under any combination of rules.
- **FR-008**: Each computed percentage discount MUST be rounded half up to a whole minor unit (2 decimal places) at the time the rule is applied, and the rounded value MUST be used for the running amount, the rule's reported discount, and all subsequent rules. Fixed-amount discounts are taken exactly as specified and MUST themselves be whole minor units (2 decimal places); a fixed amount that is not a whole minor unit MUST be rejected with DiscountError (no rounding is applied to caller-supplied fixed amounts).
- **FR-009**: Each rule MUST declare its discount type: a percentage rate applied to the current amount, or a fixed amount subtracted from the current amount. A percentage rate MUST be within 0 through 100 inclusive; a rate above 100 MUST be rejected as unappliable with DiscountError. A fixed amount MUST be positive and a whole minor unit (2 decimal places); a fixed amount that is not a whole minor unit MUST be rejected with DiscountError (non-negative result is enforced by FR-003/FR-007).

### Key Entities *(include if feature involves data)*

- **Discount Rule**: A single pricing rule consisting of a declared discount type (percentage rate or fixed amount) and its discount value, an optional cap (maximum discount this rule may contribute), and the rule's position in the application order. A rule is either well-formed and appliable, or rejected as written.
- **Application Result**: The outcome of applying a set of rules: the final amount after discounts and the ordered list of per-rule discounts.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of hand-computed order-and-cap scenarios (single-rule, multi-rule, cap-bound, uncapped) produce exactly the expected final amount and per-rule discounts.
- **SC-002**: Every invalid rule case tested (invalid rate, invalid cap, inconsistent definition) is rejected, with zero cases of silent skipping or partial application.
- **SC-003**: Applying the same rules in different orders yields results consistent with strict in-order application, verified in at least one order-sensitivity test.
- **SC-004**: No scenario, including edge cases (cap equal to discount, zero cap, empty rule list, discount exceeding remaining amount), ever produces a negative final amount or an unexplained discount value.

## Assumptions

- Rules are supplied by the caller as an ordered collection; the caller controls application order by list position.
- Amounts are monetary values; discounts are expressed in the same units as the amount.
- Rejection means the operation fails as a whole with a clear indication of the offending rule; no attempt is made to apply the remaining rules.
- The feature is scoped to the discount application logic itself; rule storage, persistence, and UI are out of scope.
