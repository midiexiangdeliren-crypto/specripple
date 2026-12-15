# Feature Specification: Discount Rules with Per-Rule Caps and Strict Application Order

**Feature Branch**: `001-feature`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Support discount rules with per-rule caps and strict application order in src/pricing/discounts.py. apply_rules must return the final amount and the per-rule discounts, and must reject rules that cannot be applied as written."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Apply a Single Discount Rule (Priority: P1)

A pricing operator calculates a discounted amount for a purchase by applying a set of discount rules to an order amount. Each applicable rule reduces the amount according to its definition, and the operator receives both the final amount to charge and a breakdown showing how much discount each rule contributed.

**Why this priority**: This is the core value of the feature — without correct application of discount rules to an amount, no downstream behavior (caps, ordering, rejection) has meaning.

**Independent Test**: Can be fully tested by providing an order amount with one or more applicable rules and verifying the returned final amount and per-rule discount breakdown are correct.

**Acceptance Scenarios**:

1. **Given** an order amount and one applicable percentage-based rule, **When** the rules are applied, **Then** the result contains a final amount equal to the original amount reduced by the rule's discount, and a per-rule breakdown showing that rule's discount amount.
2. **Given** an order amount and one applicable fixed-amount rule, **When** the rules are applied, **Then** the final amount equals the original amount minus the fixed discount, and the breakdown shows that rule's discount.
3. **Given** an order amount and no rules, **When** the rules are applied, **Then** the final amount equals the original amount and the breakdown is empty.

---

### User Story 2 - Per-Rule Caps Limit Each Rule's Discount (Priority: P2)

When a rule defines a cap (a maximum discount it may contribute), the rule's contribution never exceeds that cap, even when its raw discount computation would exceed it. The cap applies to each rule individually, not to the total discount across all rules.

**Why this priority**: Caps are an explicit requirement of the feature and protect the business from over-discounting, but they build on top of the basic application behavior from User Story 1.

**Independent Test**: Can be fully tested by applying a single rule whose raw discount exceeds its defined cap and verifying the rule's contribution is limited to the cap while other amounts are unaffected.

**Acceptance Scenarios**:

1. **Given** a rule whose raw discount for the current amount exceeds the rule's cap, **When** the rules are applied, **Then** that rule's discount contribution equals exactly its cap.
2. **Given** a rule whose raw discount for the current amount is below its cap, **When** the rules are applied, **Then** that rule's discount contribution equals its raw discount (the cap has no effect).
3. **Given** multiple rules each exceeding their own caps, **When** the rules are applied, **Then** each rule's contribution is independently limited to its own cap.

---

### User Story 3 - Strict Application Order (Priority: P2)

Rules are applied in a strict, caller-controlled order. Each rule in the sequence is evaluated against the amount remaining after the previous rules have been applied, and the order in which rules are supplied determines the outcome.

**Why this priority**: Ordering changes the final amount for many rule combinations, so callers rely on it being deterministic and exactly as specified; it is a correctness requirement on par with caps.

**Independent Test**: Can be fully tested by applying the same set of rules in two different orders and verifying the results match the order-specific expectations.

**Acceptance Scenarios**:

1. **Given** the same set of rules supplied in two different orders, **When** the rules are applied, **Then** the final amount and per-rule discounts differ according to the specified order (order matters).
2. **Given** rules supplied in a specific order, **When** each rule is applied, **Then** each rule's discount is computed against the amount remaining after all previously applied rules, not against the original amount.

---

### User Story 4 - Reject Rules That Cannot Be Applied As Written (Priority: P3)

When a rule in the supplied set cannot be applied exactly as it is written (for example, its definition is incomplete, contradictory, or nonsensical for the current amount), the operation does not silently ignore, skip, or reinterpret that rule. The rule is rejected in a way that is visible to the caller.

**Why this priority**: This is a safety/contract behavior that prevents silent mispricing, but it only triggers in error conditions rather than the primary happy path.

**Independent Test**: Can be fully tested by supplying one valid rule and one rule that cannot be applied as written, and verifying the operation rejects the invalid rule rather than silently skipping it.

**Acceptance Scenarios**:

1. **Given** a rule set containing a rule that cannot be applied as written, **When** the rules are applied, **Then** the operation rejects the invocation rather than producing a silently corrected result.
2. **Given** a rule set where every rule can be applied as written, **When** the rules are applied, **Then** no rejection occurs and the result is produced normally.

---

### Edge Cases

- What happens when the accumulated discounts would reduce the amount below zero? The final amount is floored at zero and the invocation returns the normal result, including the per-rule discount breakdown as computed (each rule's contribution is its capped discount; the floor applies only to the final amount).
- What happens when a rule has a cap of exactly zero? The rule is applicable: it runs in its normal position in the application order, contributes a discount of zero, and appears in the per-rule breakdown with 0. It is NOT a rejection condition under FR-007/FR-008.

## Clarifications

### Session 2026-12-05

- Q: When the accumulated discounts would reduce the order amount below zero, should the final amount be floored at zero, or should the invocation be rejected? → A: Floor the final amount at zero and return the applied discount breakdown normally; this is not treated as a rejection condition.
- Q: When a rule has a cap of exactly zero, is it applicable or rejected as not applicable as written? → A: Applicable. A zero cap is well-defined and internally consistent: the rule runs, contributes a discount of zero, and appears in the per-rule breakdown with 0; it does not trigger rejection under FR-007/FR-008.
- Q: When rules are individually applicable but their combination produces a nonsensical intermediate amount (e.g., a rule evaluating against a zero remaining amount), should the invocation be rejected or continue? → A: Neither rejection nor skip-and-continue: application stops as soon as the remaining amount reaches zero. Rules after that point are not evaluated and do not appear in the per-rule breakdown; the result returned is normal (not a rejection).
- What happens when the remaining amount reaches zero partway through the rule sequence? Application stops immediately: subsequent rules are not evaluated and do not appear in the per-rule breakdown. This early termination is NOT a rejection condition under FR-007/FR-008, and it is distinct from a zero-cap rule, which still runs and appears in the breakdown with 0.
- Q: When a rule's cap is defined but its base discount type makes the cap meaningless (e.g., mismatched units), should the rule be rejected or the cap coerced? → A: A cap is always a non-negative whole number of minor units, for both percentage and fixed rules, applied to the discount after the rule's initial calculation; there is no percentage-denominated cap, so unit mismatch cannot arise.
- Q: How should fractional discount amounts be rounded (e.g., a 15% discount on 100.33, or minor-unit caps applied to percentage discounts)? → A: Each percentage discount is rounded half-up to a whole number of minor units immediately after the rule's initial calculation and before the cap is applied; the cap itself is always a whole number of minor units.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The pricing capability MUST allow discount rules to be applied to a base order amount, producing a final amount.
- **FR-002**: The result MUST include, alongside the final amount, a per-rule breakdown of the discount contributed by each applied rule.
- **FR-003**: Each discount rule MUST support an optional per-rule cap that limits the maximum discount that rule can contribute. A cap is always a non-negative whole number of minor units, regardless of whether the rule's discount computation is percentage-based or fixed-amount, and it is applied to the discount after the rule's initial calculation; there is no percentage-denominated cap. A cap of zero is a valid, applicable configuration: the rule runs, contributes a discount of zero, and appears in the breakdown with 0; it MUST NOT be rejected under FR-007/FR-008. For percentage-based rules, the discount is rounded half-up to a whole number of minor units after the initial calculation and before the cap is applied (see FR-012).
- **FR-004**: The system MUST enforce each rule's cap individually; one rule's cap MUST NOT affect any other rule's contribution.
- **FR-005**: The system MUST apply rules in the strict order in which they are supplied, with each rule evaluated against the amount remaining after previously applied rules. If the remaining amount reaches zero, application MUST stop immediately: subsequent rules are not evaluated and do not appear in the per-rule breakdown. This early stop MUST NOT trigger rejection under FR-007/FR-008.
- **FR-006**: The system MUST NOT reorder, deduplicate, or otherwise rearrange supplied rules; application order is exactly the supplied order.
- **FR-007**: The system MUST reject rules that cannot be applied exactly as written (incomplete, contradictory, or undefined for the current amount), rather than silently skipping or reinterpreting them.
- **FR-008**: When any supplied rule is rejected, the system MUST NOT produce a normal priced result; the rejection MUST be visible to the caller.
- **FR-009**: The system MUST NOT return a negative final amount. When accumulated discounts would reduce the amount below zero, the system MUST floor the final amount at zero and return the normal result (including the per-rule breakdown); this situation is NOT a rejection condition under FR-007/FR-008.
- **FR-010**: The system MUST handle an empty rule set by returning the original amount unchanged with an empty per-rule breakdown.
- **FR-011**: The per-rule discount breakdown MUST account for cap limiting, i.e., a capped rule's breakdown entry reflects the capped contribution, not the raw computed discount.
- **FR-012**: Percentage-based discount computations MUST be rounded half-up to a whole number of minor units immediately after the rule's initial calculation and before the cap is applied. Fixed-amount discounts are already whole minor units and require no rounding. All subsequent arithmetic (cap limiting, remaining-amount updates, final amount) operates on whole minor units, ensuring deterministic, reproducible results (SC-003).

### Key Entities *(include if feature involves data)*

- **Discount Rule**: A single pricing rule with a discount computation (e.g., percentage or fixed amount), an optional per-rule cap limiting its maximum contribution, and a defined position in the application order.
- **Application Result**: The outcome of applying a rule set: the final amount and the per-rule breakdown of discount contributions in application order.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of rule applications produce a final amount plus a per-rule breakdown; no application returns a final amount without its breakdown.
- **SC-002**: For any rule whose raw discount exceeds its cap, the applied contribution equals the cap in 100% of cases.
- **SC-003**: Applying the same rule set in different orders yields order-specific results deterministically (repeated invocations with identical inputs always produce identical outputs).
- **SC-004**: 100% of invocations containing a rule that cannot be applied as written are rejected rather than silently priced.
- **SC-005**: A caller can determine how much discount each rule contributed to the final price without recomputing discounts themselves.

## Assumptions

- The feature targets the pricing module at src/pricing/discounts.py; the specification describes behavior, not implementation details.
- Discount rules are supplied by the caller for each invocation; rule persistence and management (CRUD, storage) are out of scope for this feature.
- Amounts are monetary values in whole minor units; percentage discounts are rounded half-up to whole minor units before any cap is applied (see FR-012).
- Rules are evaluated sequentially, one at a time; parallel or batched evaluation is out of scope.
- Rejection of inapplicable rules is an error-visible behavior; the exact error presentation mechanism follows the module's existing conventions.
