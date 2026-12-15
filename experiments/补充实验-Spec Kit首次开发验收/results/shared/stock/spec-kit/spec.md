# Feature Specification: In-Memory Stock Reservation

**Feature Branch**: `001-feature`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "Implement a small in-memory stock reservation operation. A batch of requests should reserve available items without overselling, and retrying a request already handled should not reserve twice. Return updated inventory and reservations with a result for each request. Avoid modifying caller-owned inputs."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reserve items for a batch of requests (Priority: P1)

An operator submits a batch of reservation requests (each with a request identifier, a SKU, and a quantity) against current stock. For each request, the system reserves the requested quantity when enough of that SKU is available, reduces the remaining stock accordingly, and reports a per-request success outcome. When a request asks for more than remains available, that request fails without taking partial stock and without affecting other requests in the same batch.

**Why this priority**: This is the core value of the feature — converting available stock into reservations without ever overselling.

**Independent Test**: Can be fully tested by submitting a batch of requests against known starting stock and verifying that accepted requests reduce stock by exactly the requested amounts, rejected requests leave stock untouched, and no SKU ever goes below zero.

**Acceptance Scenarios**:

1. **Given** stock of 10 units for a SKU, **When** a batch contains a request for 6 units of that SKU, **Then** that request succeeds, remaining stock is 4, and the reservation records 6 units for that request.
2. **Given** stock of 10 units for a SKU, **When** a batch contains requests for 7 and 5 units of that SKU, **Then** only one request succeeds (the other is rejected as insufficient stock), remaining stock is 3 or 5 depending on processing order, and no oversell occurs.
3. **Given** stock of 0 units for a SKU, **When** a request asks for 1 unit of that SKU, **Then** the request fails with an insufficient-stock status, remaining stock stays 0, and no reservation is created for it.
4. **Given** a request for a SKU that does not exist in stock, **When** the batch is processed, **Then** that request fails with an unknown-item status and other requests in the batch are unaffected.

---

### User Story 2 - Idempotent retry of already-handled requests (Priority: P2)

A caller may retry a request that was already handled (for example, after a network or process failure). When a batch contains a request whose identifier was already processed, the system recognizes it, does not reserve anything again, and returns the same outcome status for that request as before, leaving stock and reservations unchanged for the retried request.

**Why this priority**: Prevents double reservations from duplicate deliveries of the same request — a correctness requirement, but it builds on the basic reservation flow.

**Independent Test**: Can be fully tested by processing a batch once, then re-submitting a batch containing the same request identifiers and verifying that stock and reservations are identical after both runs and the retried requests report an already-handled (or original) status rather than reserving again.

**Acceptance Scenarios**:

1. **Given** a request with identifier R1 was already processed successfully, **When** a new batch contains R1 again, **Then** no additional stock is reduced and no additional reservation quantity is recorded for R1.
2. **Given** a batch contains both a retried identifier R1 and a new identifier R2, **When** the batch is processed, **Then** R1 is skipped as already handled while R2 is processed normally.
3. **Given** a request with identifier R1 previously failed, **When** R1 is retried, **Then** it is not treated as already-handled in a way that blocks re-evaluation; the outcome reflects the current retry attempt (see Assumptions).

---

### User Story 3 - Receive complete results without input corruption (Priority: P3)

After a batch is processed, the caller receives the updated remaining inventory, the current reservations, and one outcome per submitted request, in the order the requests were submitted. The caller's own input data (stock mapping, request list, and any previously supplied reservations) is left unmodified — all updates are confined to the returned results.

**Why this priority**: Contract completeness and input safety; essential for trustworthy reuse but adds no new business behavior beyond stories 1–2.

**Independent Test**: Can be fully tested by deep-copying all inputs before the call, processing a batch, and verifying the returned structures match expected stock/reservations/outcomes while the original inputs are byte-for-byte identical to their copies.

**Acceptance Scenarios**:

1. **Given** a batch of N requests, **When** processing completes, **Then** exactly N outcomes are returned, each pairing the original request identifier with a status.
2. **Given** any inputs, **When** the operation runs, **Then** the caller's stock mapping, request list, and existing reservation mapping are unchanged afterwards.

### Edge Cases

- What happens when a batch contains two different request identifiers asking for the same SKU and combined quantities exceed stock? Only as much as stock allows is reserved; the rest fail with insufficient-stock status.
- What happens when a single request asks for exactly the full remaining quantity of a SKU? It succeeds and remaining stock becomes zero.
- What happens when a request asks for zero or a negative quantity? The request fails with an invalid-request status and reserves nothing.
- What happens when a retried identifier collides with a different SKU or quantity than the original request? The retry is treated as already handled by its identifier; the original reservation stands.
- What happens when the batch is empty? The operation returns current stock, existing reservations, and zero outcomes without changes.
- What happens when existing reservations are supplied but the stock figures do not yet reflect them? Stock values are taken as given; reservations are retained and reported alongside new ones.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST process a batch of reservation requests, where each request carries a unique request identifier, a SKU, and a quantity.
- **FR-002**: System MUST reserve the requested quantity only when that SKU has sufficient available stock, and MUST reduce the remaining stock of that SKU by exactly the reserved quantity.
- **FR-003**: System MUST never allow the remaining stock of any SKU to become negative (no overselling) under any batch composition.
- **FR-004**: System MUST reject (with an explicit insufficient-stock status) any request whose quantity exceeds the available stock at the time it is processed, without reserving any part of it.
- **FR-005**: System MUST recognize a request identifier that was already handled and MUST NOT reserve stock a second time for it; the outcome for such a request must indicate it was already handled.
- **FR-006**: System MUST return, after processing: the updated remaining inventory per SKU, the set of reservations (including previously existing ones), and one outcome per input request pairing each request identifier with a status.
- **FR-007**: System MUST NOT modify caller-owned input data (stock, request list, existing reservations); all changes must be reflected only in returned results.
- **FR-008**: System MUST reject requests with invalid quantities (zero, negative, or missing SKU) with an explicit status, without affecting other requests.
- **FR-009**: System MUST preserve the order of outcomes to match the order of the input requests.
- **FR-010**: System MUST preserve previously existing reservations and report them together with newly created ones.

### Key Entities *(include if feature involves data)*

- **Stock**: A mapping of SKU (item identifier) to available quantity for that SKU.
- **Reservation Request**: A single demand expressed as a unique request identifier, a target SKU, and a quantity to reserve.
- **Reservation**: A fulfilled demand recorded as request identifier, SKU, and reserved quantity; identified uniquely by request identifier so retries can be detected.
- **Outcome**: The per-request result pairing a request identifier with a status (e.g., reserved, insufficient stock, already handled, invalid request, unknown SKU).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Processing a batch of requests always leaves every SKU's remaining stock greater than or equal to zero (100% of runs, verified by batch tests including competing requests).
- **SC-002**: Re-submitting the same request identifiers any number of times results in exactly one reservation per identifier — stock after retries equals stock after the first run in 100% of cases.
- **SC-003**: Every submitted request receives exactly one outcome, in input order, in 100% of batches.
- **SC-004**: Caller-supplied inputs remain unmodified after processing, verified in 100% of test runs by comparison against pre-call copies.
- **SC-005**: A batch of typical size (hundreds of requests across dozens of SKUs) completes without perceptible delay in a single operation (in-memory processing completes in well under a second).

## Assumptions

- Stock quantities are non-negative integers; quantities in requests are also integer counts (no fractional units).
- Processing order within a batch follows the order requests are supplied; when competing requests cannot all be satisfied, earlier requests in the batch are served first (first-come-first-served within the batch).
- "Already handled" is determined solely by request identifier, regardless of whether the original attempt succeeded or failed; a retried identifier returns an already-handled outcome rather than being re-executed (except where noted in User Story 2 scenario 3: if the original attempt failed, the retry may be re-evaluated against current stock — the identifier-based deduplication applies to successful reservations).
- Reservations are tracked by request identifier; a request identifier maps to at most one reservation.
- The operation is single-threaded/in-memory; no persistence, concurrency control, or cross-process coordination is in scope.
- Unknown SKUs (not present in stock) are rejected with an explicit status rather than implicitly created with zero stock.
- The operation returns data; it does not print, log externally, or interact with any user interface.
