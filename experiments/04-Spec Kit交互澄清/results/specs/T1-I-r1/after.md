# Feature Specification: Exact Multi-Currency Money Operations

**Feature Branch**: `001-feature`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Add exact multi-currency support to the pricing library: parsing must not silently round over-precise input, add allocate(amount, weights) to split an amount across weights, and add convert(amount, rate, from_currency, to_currency) to convert between currencies at a given rate. Implement all of it in src/pricing/money.py and keep the existing behaviour for valid inputs."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reject Over-Precise Parsed Amounts (Priority: P1)

As a developer using the pricing library, when I parse a monetary string that has more decimal places than the target currency supports (e.g. `"1.005"` for USD), I must not receive a silently rounded value. Parsing must either return the exact value or fail loudly, so that no money is created or destroyed by hidden rounding.

**Why this priority**: Silent rounding during parsing is a correctness hazard: it can corrupt ledger totals and billing amounts invisibly. This is the core "exactness" guarantee of the feature.

**Independent Test**: Can be fully tested by calling the parse function with an over-precise string in a currency with 2 decimal places and verifying that the result is an explicit rejection (or explicitly exact representation), not a rounded integer. Existing valid-input parsing (e.g. `"12.34"` USD, `"100"` JPY, `"1.234"` KWD) continues to behave exactly as before.

**Acceptance Scenarios**:

1. **Given** currency USD (2 decimal places), **When** parsing `"1.005"` (over-precise), **Then** the system rejects the request with a clear error (no rounding option is provided).
2. **Given** currency USD, **When** parsing `"12.34"`, **Then** the result is 1234 minor units (existing behaviour preserved).
3. **Given** currency JPY (0 decimal places), **When** parsing `"100.7"` (over-precise for JPY), **Then** the system rejects the request with a clear error (same policy as USD case).
4. **Given** currency KWD (3 decimal places), **When** parsing `"1.234"`, **Then** the result is 1234 minor units (existing behaviour preserved).
5. **Given** any supported currency, **When** parsing a non-numeric string, **Then** the existing error behaviour is preserved.

---

### User Story 2 - Allocate an Amount Across Weights (Priority: P2)

As a developer using the pricing library, when I split a total amount across several weights (e.g. splitting a 100 USD charge across line items weighted 1:1:1), I receive parts that are exact in minor units and whose sum equals the original amount — no lost or invented fractions of a cent.

**Why this priority**: Allocation is the primary new capability: proportional splitting is a common billing need (proration, cost sharing) and must conserve the total exactly.

**Independent Test**: Can be fully tested by calling allocate with a total and a set of weights, checking that each part is an integer number of minor units and that the parts sum exactly to the input total.

**Acceptance Scenarios**:

1. **Given** amount 100 (minor units) and weights `[1, 1, 1]`, **When** allocating, **Then** the three parts sum to exactly 100 and each part is a whole number of minor units, with leftover minor units distributed to the parts with the largest fractional remainders (ties broken by earliest position in the input order; e.g. 100 across `[1, 1, 1]` yields 34, 33, 33).
2. **Given** an amount that divides exactly by the weights (e.g. 90 with weights `[1, 2]`), **When** allocating, **Then** parts are the exact proportional values (30 and 60).
3. **Given** weights that sum to zero or contain negative values, **When** allocating, **Then** the system rejects the request with a clear error rather than producing parts.
4. **Given** a single weight, **When** allocating, **Then** the single part equals the full amount.
5. **Given** an empty weights list, **When** allocating, **Then** the system rejects the request with a clear error.

---

### User Story 3 - Convert Between Currencies at a Given Rate (Priority: P3)

As a developer using the pricing library, when I convert an amount from one currency to another at an explicitly supplied rate, I receive the converted amount expressed in the target currency's minor units, with rounding behaviour that is exact and predictable.

**Why this priority**: Conversion completes the multi-currency story, but it depends on the same exactness foundations as Stories 1–2 and is independently useful only once parsing and allocation are trustworthy.

**Independent Test**: Can be fully tested by calling convert with a known amount and rate (e.g. 1234 USD minor units at rate 0.5) and verifying the returned value is expressed in the target currency's minor units and is exactly as specified by the rounding policy.

**Acceptance Scenarios**:

1. **Given** 1234 USD minor units and rate 0.5 converting USD to EUR (both 2 decimals), **When** converting, **Then** the result is 617 EUR minor units (exact, no rounding needed).
2. **Given** a conversion whose mathematical result is not a whole number of target minor units (e.g. 1001 USD minor units at rate 0.5 to EUR, both 2 decimals, yielding 500.5), **When** converting, **Then** the result is rounded exactly once to the nearest whole target minor unit, with exact-half ties resolved to the even neighbouring value (e.g. 500.5 → 500).
3. **Given** an unknown currency code, **When** converting, **Then** the system rejects the request with a clear error.
4. **Given** a rate of zero or a negative rate (e.g. 0 or −0.5), **When** converting, **Then** the system rejects the request with an AmountError; conversion is only defined for positive rates.

---

### Edge Cases

- What happens when parsing input like `"0.001"` for USD (over-precise but smaller than one minor unit)?
- What happens when parsing input with trailing zeros such as `"1.200"` for KWD (exactly representable despite three decimals)?
- What happens when allocating amount 1 across weights `[1, 1, 1]` where the proportional split of every part is fractional?
- What happens when allocating a zero amount?
- What happens when allocating a negative amount (credit/negative charge)? — Resolved: the absolute amount is split with the same largest-remainder rule and every part is negated; parts sum exactly to the negative total.
- What happens when converting between currencies with different exponents (e.g. USD → JPY, USD → KWD) so the rate interacts with differing minor-unit scales?
- What happens when converting an amount whose source and target currency are identical?
- What happens with extremely large amounts near integer overflow boundaries?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The amount parser MUST reject input values that are more precise than the target currency supports with a clear error; no rounding option or caller-chosen policy is provided for over-precise input.
- **FR-002**: The amount parser MUST preserve existing behaviour for all currently valid inputs (values representable exactly in the target currency, and existing error handling for non-numeric input).
- **FR-003**: The system MUST provide an operation to allocate an amount across a list of positive weights, returning one part per weight.
- **FR-004**: Allocation MUST conserve the total exactly: the sum of returned parts MUST equal the input amount in minor units.
- **FR-005**: Allocation MUST return whole minor-unit parts (no fractional minor units).
- **FR-006**: Allocation MUST apply the largest-remainder rule when the proportional split is not exact: each part receives the floor of its proportional share, and leftover minor units are distributed to the parts with the largest fractional remainders, ties broken by earliest position in the input weight order.
- **FR-006a**: Allocation MUST accept negative amounts: it computes the split of the absolute amount using the same largest-remainder rule (FR-006) and then negates every part, conserving the negative total exactly.
- **FR-007**: Allocation MUST reject invalid weights (empty list, zero total weight, negative weights) with a clear error.
- **FR-008**: The system MUST provide an operation to convert an amount from a source currency to a target currency at a caller-supplied rate.
- **FR-008a**: Conversion MUST reject a rate of zero or a negative rate with a clear error (AmountError); only positive rates are valid inputs.
- **FR-009**: Conversion MUST return the result expressed in the target currency's minor units.
- **FR-010**: Conversion MUST round the exact converted value exactly once to the nearest whole target minor unit, using round-half-even (banker's rounding: exact-half ties go to the even neighbouring minor-unit value); no double rounding and no caller-chosen rounding mode.
- **FR-011**: Conversion MUST reject unknown currency codes with a clear error, consistent with existing currency handling.
- **FR-012**: All new operations MUST live within the existing money handling module of the pricing library, keeping the public surface of existing functions unchanged.

### Key Entities *(include if feature involves data)*

- **Amount**: A monetary value expressed as an integer number of minor units together with a currency; the currency determines the number of decimal places (exponent) of the minor unit.
- **Currency**: A code with a defined minor-unit exponent (e.g. 2 for USD/EUR, 0 for JPY, 3 for KWD); unknown codes are invalid.
- **Weight set**: An ordered list of positive weights used to proportionally split one amount into parts.
- **Rate**: The caller-supplied multiplier used to convert an amount from a source currency to a target currency.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of parsing operations on over-precise input produce an explicit rejection error; zero cases of silent rounding.
- **SC-002**: For every allocation performed, the parts sum exactly to the input amount in 100% of cases (verified across representative weight sets including non-exact splits).
- **SC-003**: All previously valid parsing and formatting inputs continue to produce identical results (no behavioural regression).
- **SC-004**: Developers can split an amount across weights and convert between two currencies using only the new operations, without custom remainder or rounding logic of their own.

## Clarifications

### Session 2026-12-05

- Q: When parsing an over-precise amount like `"1.005"` for USD, should the parser reject it with an error by default, or support an explicit caller-chosen rounding mode as an opt-in? → A: Always reject over-precise input with an error; no rounding option at all (Option A).
- Q: When `allocate` splits an amount across weights and the proportional split is not exact in minor units (e.g. 100 across weights `[1, 1, 1]`), which parts should absorb the leftover minor units? → A: Largest-remainder rule — floor all parts, distribute leftovers to the parts with the largest fractional remainders, ties broken by original input order (Option A).
- Q: When `convert` produces a result that is not a whole number of target-currency minor units (e.g. 1001 USD minor units at rate 0.5 to EUR), what rounding should apply? → A: Round once to the nearest whole target minor unit, with ties to even (half-even / banker's rounding) (Option C).
- Q: When `convert` is given a rate of zero or a negative rate, should the function reject the request or accept it and produce the mathematically converted result? → A: Reject rates ≤ 0 with a clear error (AmountError); only positive rates are valid (Option A).
- Q: When `allocate` receives a negative amount (e.g. −100 across weights `[1, 1, 1]`), should parts follow the same largest-remainder rule with floors rounded toward negative infinity, or should the operation reject negative amounts? → A: Accept negative amounts — allocate the absolute amount using the same largest-remainder rule and tie break, then negate every share; the negative total is conserved exactly (Option C).

## Assumptions

- The set of supported currencies and their exponents (USD/EUR: 2, JPY: 0, KWD: 3) remains as currently defined; no new currencies are introduced by this feature.
- "Exact" means integer minor units; fractional minor units are never produced by any new operation.
- Weights in allocate are proportional shares, not percentages; their absolute scale does not matter, only their relative proportions.
- The conversion rate is supplied by the caller; the feature does not fetch market rates from any external source.
- Existing error types and messages for invalid currency codes and non-numeric input remain unchanged.
- Negative amounts (credits) are legal inputs to the new operations unless stated otherwise in clarification answers.
