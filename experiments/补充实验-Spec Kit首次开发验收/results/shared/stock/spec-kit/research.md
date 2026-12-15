# Phase 0 Research: In-Memory Stock Reservation

All NEEDS CLARIFICATION items from the plan template were resolved from the spec and the existing `app.py` stub; no open unknowns remain.

## R1: Language and runtime

- **Decision**: Python 3, standard library only, implemented inside `app.py` as `reserve_batch(stock, requests, existing=None)`.
- **Rationale**: The stub in `app.py` already fixes the language, module, and signature; the spec describes a pure in-memory operation, so no framework or persistence layer is warranted.
- **Alternatives considered**: A service class or package layout — rejected as over-engineering for a single pure function.

## R2: Data shapes

- **Decision**: `stock`: `dict[str, int]` (SKU → quantity). `requests`: iterable of `(request_id, sku, quantity)` tuples. `existing`: optional `dict[request_id, (sku, quantity)]` of prior reservations. Returns `(remaining_stock: dict[str, int], reservations: dict[request_id, (sku, quantity)], outcomes: list[(request_id, status)])`.
- **Rationale**: The `app.py` docstring explicitly specifies these shapes; tuples keep the contract lightweight and hashable.
- **Alternatives considered**: Dataclasses for requests/reservations — rejected; the docstring contract fixes tuples and callers supply plain tuples.

## R3: Idempotency semantics for retried identifiers

- **Decision**: Deduplicate by request identifier only for requests that were **successfully reserved** (identifier present in the final reservation map). A retried successful identifier returns status `already_handled` with no new reservation. A previously failed identifier is re-evaluated against current stock on retry (per spec User Story 2 scenario 3 and Assumptions).
- **Rationale**: The spec's assumption section states identifier-based deduplication applies to successful reservations; failure outcomes are not recorded, so a failed request carries no state that can be "already handled".
- **Alternatives considered**: Remembering all seen identifiers including failures — rejected; it would block legitimate re-evaluation of failed requests, contradicting the spec.

## R4: Failure ordering and status vocabulary

- **Decision**: Validation order per request: (1) missing/empty SKU or quantity not a positive integer → `invalid_request`; (2) SKU not present in stock → `unknown_sku`; (3) already successfully handled → `already_handled`; (4) quantity > remaining stock → `insufficient_stock`; otherwise → `reserved`.
- **Rationale**: One explicit status per spec FR-004/FR-005/FR-008 and edge cases; a deterministic check order avoids ambiguity when several failure conditions overlap (e.g., invalid quantity on an unknown SKU).
- **Alternatives considered**: Evaluating duplicates before validity — rejected; an invalid request must fail with an explicit invalid status regardless of identifier history.

## R5: Non-mutation of caller inputs

- **Decision**: Copy `stock` (including any SKU created during processing) into an internal working dict; copy `existing` into the internal reservation map; never append to or modify the caller's request list. Only returned structures contain updates.
- **Rationale**: FR-007 / SC-004 require byte-for-byte identical caller inputs after the call; deep-copying the two mappings is cheap at the target scale.
- **Alternatives considered**: Mutating `stock` in place and returning it — rejected, violates FR-007.

## R6: Batch processing order

- **Decision**: Process requests strictly in submission order (first-come-first-served within the batch), matching spec Assumptions; competing requests that cannot all be satisfied are served earliest-first.
- **Rationale**: Spec assumption; also makes acceptance scenario 2 deterministic (remaining stock is 3 when the 7-unit request precedes the 5-unit request).
- **Alternatives considered**: Any reordering or optimization pass — rejected, unnecessary for in-memory single-threaded scope.

## R7: Unknown SKUs and pre-existing reservations

- **Decision**: SKUs absent from `stock` fail with `unknown_sku` (never implicitly created with zero stock). Pre-existing reservations from `existing` are carried through unchanged and reported together with new ones (FR-010); stock values are taken as given even if they don't reflect those reservations.
- **Rationale**: Spec assumptions and edge cases.
- **Alternatives considered**: Defaulting unknown SKUs to 0 — explicitly excluded by the spec.
