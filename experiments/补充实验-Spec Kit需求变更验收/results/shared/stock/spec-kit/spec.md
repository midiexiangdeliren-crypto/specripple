# Feature Specification: Minimum Stock Floors for Batch Reservation

**Feature Branch**: `001-feature`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description (BRIEF.md): "Add an optional keyword-only minimum_stock mapping to reserve_batch so some stock stays available for other channels. Reject a request if accepting it would bring remaining stock below the floor for that SKU. A floor can be zero, and a SKU absent from the mapping has no floor. Use the existing insufficient_stock outcome. Validate that floors are non-negative whole units. Requests still run in their existing order. Preserve the original API and behaviour when the option is omitted."

**Change type**: Amendment to the existing In-Memory Stock Reservation feature. All behaviour defined in [previous-spec](<../../../../../补充实验-Spec Kit首次开发验收/results/shared/stock/spec-kit/spec.md>) remains in force unless modified below.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reserve stock while honoring per-SKU floors (Priority: P1)

An operator submits a batch of reservation requests and supplies an optional stock-floor mapping (SKU → minimum quantity that must remain available for other channels). For each request, the system reserves the requested quantity only if, after the deduction, the remaining stock for that SKU would still be at or above the SKU's floor. When accepting the request would push remaining stock below the floor, that request is rejected with the existing insufficient-stock outcome — no partial reservation, no effect on other requests in the batch. A SKU with no entry in the floor mapping has no floor, and a floor of zero permits full depletion (only the existing non-negativity rule applies).

**Why this priority**: This is the core change — keeping stock available for other channels is the entire reason for the feature.

**Independent Test**: Can be fully tested by submitting a batch with a floor mapping against known starting stock and verifying that accepted requests never leave a floored SKU below its floor, requests that would breach the floor are rejected with insufficient-stock status and reserve nothing, and unfloored SKUs behave exactly as before.

**Acceptance Scenarios**:

1. **Given** stock of 10 units for a SKU with a floor of 3, **When** a request asks for 6 units, **Then** it succeeds (remaining 4 ≥ 3) and the reservation records 6 units.
2. **Given** stock of 10 units for a SKU with a floor of 3, **When** a request asks for 8 units, **Then** it is rejected with an insufficient-stock status, remaining stock stays 10, and no reservation is created.
3. **Given** stock of 10 units for a SKU with a floor of 3, **When** a batch contains requests for 8 and then 5 units, **Then** the 8-unit request is rejected (10−8=2 < 3) and the 5-unit request succeeds (10−5=5 ≥ 3); remaining stock is 5, and the rejected request reserved nothing.
4. **Given** a floor mapping that omits a SKU, **When** requests for that SKU are processed, **Then** the SKU behaves as before: it may be drawn down to zero (original non-negativity rule only).
5. **Given** a floor of 0 for a SKU, **When** a request asks for the entire remaining stock, **Then** it succeeds and remaining stock becomes 0 (a zero floor is a valid floor and adds no restriction beyond non-negativity).

---

### User Story 2 - Valid floors only (Priority: P2)

A caller supplying the floor mapping must express every floor as a non-negative whole number of units (a non-negative integer). Negative values, fractional values, and non-numeric values are not valid floors. Invalid floor configuration is rejected up front, before any request is processed, so a misconfigured call cannot half-apply.

**Why this priority**: Protects the correctness of the core change; without it a typo (e.g., a negative floor) could silently lock or wrongly expose stock.

**Independent Test**: Can be fully tested by calling with floor mappings containing negative, fractional, and non-integer values and verifying the call is rejected before any request is evaluated, with stock and reservations untouched.

**Acceptance Scenarios**:

1. **Given** a floor mapping containing a negative floor for any SKU, **When** the batch is submitted, **Then** the call is rejected as invalid configuration before any request is processed; no outcomes, stock changes, or reservations result.
2. **Given** a floor mapping containing a fractional or non-integer floor value, **When** the batch is submitted, **Then** the same up-front rejection applies.
3. **Given** a floor mapping whose values are all non-negative whole units (including 0), **When** the batch is submitted, **Then** processing proceeds normally.

---

### User Story 3 - Optional by default (Priority: P3)

A caller who does not supply the floor mapping gets exactly the original behaviour: same call form (the new option is keyword-only and defaults to absent), same outcomes, same stock and reservation results, same ordering. Existing callers and existing tests continue to work unmodified.

**Why this priority**: Compatibility is essential but adds no new capability; it verifies the change is purely additive.

**Independent Test**: Can be fully tested by running the original batch scenarios from the previous specification without the new option and verifying results are identical to the documented original behaviour.

**Acceptance Scenarios**:

1. **Given** a batch processed without the floor option, **When** results are compared against the previous specification's documented behaviour, **Then** they are identical (statuses, stock, reservations, ordering).
2. **Given** an empty floor mapping, **When** a batch is processed, **Then** every SKU behaves as if it had no floor (equivalent to omitting the option).

### Edge Cases

- What happens when a floor equals the current remaining stock of a SKU? Any request for a positive quantity of that SKU would leave stock below the floor and is rejected with insufficient-stock status; the SKU is effectively locked until the floor is lowered (a zero-quantity request remains invalid per the original rules).
- What happens when a floor exceeds the current remaining stock? Same as above — every request for that SKU is rejected with insufficient-stock status; no error is raised for the over-stock floor itself (it is a valid non-negative whole value).
- How do floors interact with competing requests in a batch? Floors are evaluated per request at processing time against current remaining stock; earlier requests consume stock first (existing order preserved), so later requests see reduced stock and may breach the floor.
- How do floors interact with already-handled and invalid requests? Floor checking happens at the same evaluation stage as the existing insufficient-stock check; requests rejected earlier (invalid request, unknown SKU, already handled) are unaffected by floors.
- Do floors apply to previously existing reservations? No. Floors constrain only new deductions made by this batch; pre-existing reservations supplied by the caller are honored verbatim as before.
- What about a floor for a SKU that is not in stock? It is permitted but inert — the SKU cannot be reserved anyway (unknown-SKU rule); no error is raised for the extra entry.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-011**: `reserve_batch` MUST accept an optional, keyword-only stock-floor parameter (`minimum_stock`): a mapping of SKU to minimum remaining quantity. Omitting it preserves the original behaviour exactly.
- **FR-012**: For each SKU present in the floor mapping, the system MUST NOT accept a request whose acceptance would reduce the remaining stock of that SKU below the mapped floor; such requests MUST be rejected with the existing `insufficient_stock` outcome, reserving nothing.
- **FR-013**: A SKU absent from the floor mapping MUST have no floor (only the original non-negativity rule applies).
- **FR-014**: A floor value of zero MUST be valid and MUST permit full depletion of that SKU (no restriction beyond non-negativity).
- **FR-015**: The system MUST validate that every floor value is a non-negative whole number of units, and MUST reject invalid floor configuration up front — before processing any request — leaving stock, reservations, and inputs untouched.
- **FR-016**: Requests MUST continue to be processed in their existing order, and the floor check MUST take place at the same evaluation stage as the existing stock-sufficiency check.
- **FR-017**: The floor option MUST NOT alter any other existing behaviour: statuses, ordering, idempotency, input purity, and the treatment of pre-existing reservations remain as previously specified.
- **FR-018**: The floor mapping is caller-owned input and MUST NOT be modified by the call.

### Key Entities *(include if feature involves data)*

- **Stock Floor**: A caller-supplied mapping of SKU to a non-negative whole-unit minimum quantity that must remain available for that SKU after the batch; absence of a SKU means no floor. Not persisted; consulted only during the batch.

All other entities (Stock, Reservation Request, Reservation, Outcome) are unchanged from [previous-spec/spec.md](<../../../../../补充实验-Spec Kit首次开发验收/results/shared/stock/spec-kit/spec.md>).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-006**: In 100% of batches with a floor mapping, no floored SKU's remaining stock ends below its floor (verified including competing-request batches).
- **SC-007**: 100% of requests that would breach a floor are rejected with the `insufficient_stock` status and reserve nothing (no partial reservations).
- **SC-008**: 100% of calls with invalid floor values (negative, fractional, non-integer) are rejected before any request is processed, with zero side effects.
- **SC-009**: All original-specification batch scenarios, run without the floor option, produce results identical to the previously documented behaviour (existing tests pass unmodified).

## Assumptions

- Invalid floor configuration (any negative, fractional, or non-integer floor value) is a caller programming error: consistent with the existing contract's stance on malformed top-level inputs, the call fails fast with a natural validation error before processing, rather than producing per-request outcomes. A documented, explicit rejection is the requirement; the exact error style follows the implementation contract.
- Floors are evaluated against the remaining stock available at processing time (i.e., the working stock for the batch), not against gross stock minus pre-existing reservations computed retroactively.
- The floor mapping applies to the current call only; it is not remembered between calls.
- Floor entries for SKUs not present in stock are allowed but have no effect (the unknown-SKU rule already prevents reservations).
- Out of scope: any mechanism to reserve *for specific other channels* (allocation pools, per-channel quotas), persistence, or concurrency. The floor is a simple per-SKU numeric threshold.
