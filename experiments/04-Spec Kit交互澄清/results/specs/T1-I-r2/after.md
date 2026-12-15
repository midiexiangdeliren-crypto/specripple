# Feature Specification: Exact Multi-Currency Money Support

**Feature Branch**: `001-feature`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Add exact multi-currency support to the pricing library: parsing must not silently round over-precise input, add allocate(amount, weights) to split an amount across weights, and add convert(amount, rate, from_currency, to_currency) to convert between currencies at a given rate. Implement all of it in src/pricing/money.py and keep the existing behaviour for valid inputs."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Precise parsing without silent rounding (Priority: P1)

A pricing engineer loads an amount from an external source (a file, a spreadsheet, an API payload) that contains more decimal places than the currency's minor unit allows (e.g., a value with 3+ decimal places for a 2-decimal currency). Today this value may be silently rounded, causing prices that do not match the source of truth. With this feature, the library refuses to silently lose precision: the caller learns immediately that the input is over-precise and can decide what to do, rather than discovering a rounding discrepancy later in billing.

**Why this priority**: Financial correctness is the core value proposition of "exact" money handling. Silent rounding corrupts downstream totals, invoices, and reports, so eliminating it is the highest-value, independently useful change.

**Independent Test**: Can be fully tested by parsing amounts with varying decimal precision and checking that exact-precision inputs parse unchanged while over-precise inputs never silently round; delivers trustworthy input handling without needing allocation or conversion.

**Acceptance Scenarios**:

1. **Given** an amount string/value whose precision exactly matches the target currency's minor unit (e.g., "12.34" for a 2-decimal currency), **When** it is parsed, **Then** the resulting monetary value is exactly 12.34 and unchanged from the input.
2. **Given** an amount string/value with more decimal places than the target currency's minor unit (e.g., "12.345" for a 2-decimal currency), **When** it is parsed, **Then** the library rejects the input with a clear error identifying the over-precision; no rounding policy is offered, and the caller must pre-round or trim the input.
3. **Given** an amount that is valid under the existing behaviour (e.g., "12.34"), **When** it is parsed after this change, **Then** the result matches the pre-change behaviour exactly (no regression for valid inputs).

---

### User Story 2 - Weighted allocation of an amount (Priority: P2)

A pricing engineer needs to split a total amount across several items proportionally to weights (e.g., dividing a 100.00 discount across three line items weighted 1:1:2). Naive per-item rounding can make the parts sum to more or less than the total, producing books that don't balance. With this feature, the caller can allocate an amount across weights and receive parts that are individually exact monetary values and sum exactly to the original amount.

**Why this priority**: Allocation builds directly on exact parsing and is the key enabler for fair multi-item discounts and splits; it is independently valuable but depends on Story 1's exactness guarantees for its "no lost cents" promise.

**Independent Test**: Can be fully tested by allocating amounts over various weight sets and asserting each part is an exact monetary value, all parts sum to the original amount, and proportions respect the weights as closely as exactness allows; no parsing or conversion work needed.

**Acceptance Scenarios**:

1. **Given** an amount and a set of positive weights, **When** allocate is performed, **Then** the returned parts are exact monetary values (each in the same currency as the amount) and their sum equals the original amount exactly.
2. **Given** an amount that cannot be divided evenly according to the weights (e.g., 0.01 across equal weights for 3 parts), **When** allocate is performed, **Then** every part is still a valid monetary amount in the currency's minor unit, the parts sum to the original amount, and no part is silently discarded or accumulated outside the returned parts; leftover minor units are distributed by the largest-remainder rule (parts with the largest fractional remainders receive leftover units, ties broken by original input order).
3. **Given** weights containing a zero, negative value, or an empty weight list, **When** allocate is attempted, **Then** the call fails with a clear error rather than producing an invalid or partial allocation.

---

### User Story 3 - Currency conversion at an explicit rate (Priority: P3)

A pricing engineer holds a price in one currency and needs the equivalent price in another currency using a rate the caller supplies (e.g., convert 10.00 USD to EUR at rate 0.9). The library performs the conversion exactly, applies a defined rounding rule to land on the target currency's minor unit, and the result is a proper monetary value in the target currency. Because the rate is always caller-supplied, the library does not need any exchange-rate source.

**Why this priority**: Conversion completes the multi-currency story and reuses the exactness machinery, but most workflows (parsing, allocation) are usable without it; it also leaves open operational questions (rate sourcing) that stay out of the library's scope.

**Independent Test**: Can be fully tested by converting amounts at known rates and asserting the result is an exact monetary value in the target currency with the documented rounding applied; independent of parsing and allocation.

**Acceptance Scenarios**:

1. **Given** an amount, a rate, a source currency, and a target currency, **When** convert is performed, **Then** the result is a monetary value expressed in the target currency, computed from the given amount and rate.
2. **Given** a conversion whose exact result has more precision than the target currency's minor unit, **When** convert is performed, **Then** the result is rounded once to the nearest whole target minor unit, with exact .5 ties rounded to the even neighbor (half-even / banker's rounding).
3. **Given** a rate of zero or negative, or an invalid/unknown currency, **When** convert is attempted, **Then** the call fails with a clear error rather than producing a meaningless monetary value.

---

### Edge Cases

- What happens when the parsed amount is over-precise by many decimal places (e.g., 6 extra decimals)? Same no-silent-rounding guarantee as one extra decimal; the magnitude of over-precision must not change the outcome.
- What happens when allocate receives a total of zero? All parts must be zero and sum to zero.
- What happens when allocate weights are extremely skewed (e.g., 1:1000000)? Smallest-weighted part must never go below zero or below one minor unit without an explicit rule allowing it.
- What happens when converting an amount that maps to fewer decimals in the target currency (e.g., converting to a 0-decimal currency)? Result must honour the target currency's minor unit.
- What happens when the source and target currency are the same in a conversion? Same-currency conversion is a valid identity pass-through: it returns the original amount unchanged; the currency and rate must still be valid (positive rate), but the rate is not used in the arithmetic.
- What happens with non-numeric or malformed input to parsing? A clear error, consistent with existing invalid-input behaviour.
- What happens when an amount is supplied as a binary floating-point number? Out of scope for the parsing contract: the exact-precision rules apply to plain decimal text; no behaviour is defined for binary floats and no tolerance is offered for them.

## Clarifications

### Session 2026-12-05

- Q: When parsing an amount with more decimal places than the currency's minor unit allows, should the library reject it with an error, or accept it only with an explicit rounding policy? → A: Reject over-precise input with a clear error; no rounding flag/parameter is offered. Callers must pre-round or trim the input themselves.
- Q: When allocate splits an amount across weights and the parts cannot divide evenly, which rule distributes the leftover minor units among the parts? → A: Largest-remainder: compute exact shares, give leftover minor units to the parts with the largest fractional remainders; ties broken by original input order.
- Q: When convert produces a result with more precision than the target currency's minor unit allows, which rounding rule lands the result on the target currency's minor unit? → A: Round once to the nearest whole target minor unit, with exact .5 ties rounded to the even neighbor (half-even / banker's rounding).
- Q: When convert is called with the same source and target currency (e.g., USD → USD), should it be treated as a valid identity pass-through, or rejected as an error? → A: Identity pass-through: same-currency conversion is valid and returns the original amount unchanged; the currency and rate must still be valid (positive rate), but the rate is not used in the arithmetic.
- Q: When an amount is supplied as a binary floating-point number, does the exact-precision check treat it as the intended decimal, or are floats held to a different tolerance because of binary representation noise? → A: The parsing contract is defined for plain decimal text only; binary floats are not covered by the contract — the spec does not define accepting binary floats or any tolerance for them. Callers must supply decimal text.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The pricing library MUST parse monetary amounts exactly, preserving the value given by the caller whenever its precision fits the currency's minor unit. The parsing contract is defined for plain decimal text input; binary floating-point input types are not covered by this contract and no tolerance is defined for them.
- **FR-002**: The library MUST NOT silently round monetary input that has more precision than the currency's minor unit allows; parsing MUST reject over-precise input with a clear error, and no rounding-policy parameter is provided for parsing.
- **FR-003**: The library MUST provide a way to allocate an amount across a set of positive weights such that the returned parts are exact monetary values.
- **FR-004**: The parts produced by an allocation MUST sum exactly to the original allocated amount, with no value lost or invented. When the parts cannot divide evenly, leftover minor units MUST be distributed by the largest-remainder rule (parts with the largest fractional remainders receive leftover units); ties MUST be broken by original input order.
- **FR-005**: The library MUST reject allocation requests with an empty weight list, non-positive weights, or other invalid weight input.
- **FR-006**: The library MUST provide a way to convert an amount from one currency to another using a caller-supplied rate, source currency, and target currency.
- **FR-007**: A conversion result MUST be a monetary value expressed in the target currency and MUST honour the target currency's minor-unit precision, rounded once to the nearest whole minor unit with exact .5 ties rounded to the even neighbor (half-even / banker's rounding).
- **FR-008**: The library MUST reject conversions with a zero or negative rate or an invalid currency.
- **FR-011**: A conversion where the source and target currency are the same MUST be treated as a valid identity pass-through, returning the original amount unchanged; the rate MUST still be validated (positive) but MUST NOT be applied in the arithmetic.
- **FR-009**: All existing behaviour for valid inputs MUST be preserved; every operation that was valid before this change MUST produce the same result after it.
- **FR-010**: All operations MUST remain deterministic: the same inputs always produce the same outputs, with no reliance on external rate feeds or hidden state.

### Key Entities *(include if feature involves data)*

- **Monetary Amount**: A value paired with a currency; carries exact precision and is bounded by its currency's minor unit (number of decimal places). Inputs with excess precision are not silently coerced.
- **Currency**: Identifies a currency and defines its minor-unit precision (decimal places), which governs parsing, allocation parts, and conversion results.
- **Allocation**: A distribution of one amount into parts according to positive weights; the parts are amounts in the same currency and sum to the original.
- **Conversion**: A mapping of an amount from a source currency to a target currency at an explicit caller-supplied rate, producing an amount in the target currency.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of amounts whose precision fits the currency's minor unit parse to exactly the input value, verified by tests covering each supported currency precision.
- **SC-002**: 0% of over-precise inputs are silently rounded: every over-precise parse is rejected with a clear error surfacing the over-precision to the caller.
- **SC-003**: For every allocation tested across representative weight sets, the returned parts sum exactly to the allocated amount with zero discrepancy (100% of test cases).
- **SC-004**: Every conversion result is a valid amount in the target currency honouring its minor-unit precision, verified across 0-, 2-, and 3-decimal target currencies.
- **SC-005**: All pre-existing valid-input behaviours produce identical results after the change (100% of existing tests pass unmodified).

## Assumptions

- The feature applies to the existing pricing library (the brief names src/pricing/money.py as the location); the spec describes capabilities, not internal structure.
- A caller-supplied rate is the only conversion mechanism; no exchange-rate lookup or feed is in scope.
- Currencies are identified by standard codes, and the library knows or can be told each currency's minor-unit precision.
- "Existing behaviour for valid inputs" means all currently accepted inputs continue to parse and compute identically; only the over-precise-input case changes.
- Negative amounts follow the same rules as positive amounts (no special casing) unless existing behaviour dictates otherwise.
- Parsing accepts plain decimal text; binary floating-point input types are outside the parsing contract and carry no defined tolerance.
