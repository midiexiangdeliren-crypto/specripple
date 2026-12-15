# Quickstart: In-Memory Stock Reservation Validation

Validation guide for `reserve_batch` in `app.py`. Implementation details live in `tasks.md` (tasks phase); see [contracts/api.md](./contracts/api.md) and [data-model.md](./data-model.md) for the full contract.

## Prerequisites

- Python 3 installed and on PATH
- Working directory: repository root (`stock/`)
- `app.py` present with `reserve_batch` implemented (stub currently raises `NotImplementedError`)

## Run

```bash
python -c "from app import reserve_batch"
```

Expected: no import error (implementation present, stub replaced).

## Validation Scenarios

### 1. Basic reservation (US1, spec scenario 1)

Stock 10 of a SKU, batch requests 6 → expect `reserved`, remaining stock 4, reservation of 6 recorded.

### 2. Competing requests (US1, spec scenario 2, SC-001)

Stock 10, requests for 7 and 5 (in that order) → first succeeds, second is `insufficient_stock`, remaining stock 3, never negative.

### 3. Zero stock (US1, spec scenario 3)

Stock 0, request 1 → `insufficient_stock`, stock stays 0, no reservation created.

### 4. Unknown SKU (US1, spec scenario 4)

Request a SKU absent from stock → `unknown_sku`; other requests in the same batch are unaffected.

### 5. Idempotent retry (US2, SC-002)

Process a batch, then re-submit the same request_id → `already_handled`; stock and reservations identical after both runs; exactly one reservation per identifier.

Mixed batch: retried id R1 plus new id R2 → R1 skipped, R2 processed normally.

### 6. Failed request retried (US2 scenario 3)

A request that failed `insufficient_stock` is re-submitted after stock becomes sufficient → it is re-evaluated and can succeed.

### 7. Invalid requests (FR-008, edge cases)

Quantities of 0, negative, or non-integer; missing/empty SKU → `invalid_request`, nothing reserved, other requests unaffected.

### 8. Results completeness and order (US3, SC-003, FR-009)

Batch of N requests → exactly N outcomes in input order, each pairing the original request_id with a status.

### 9. Input purity (US3, SC-004, FR-007)

Deep-copy `stock`, `requests`, `existing` before the call; after the call the originals are byte-for-byte identical to the copies.

### 10. Edge cases

- Empty batch → current stock, existing reservations, zero outcomes, no changes.
- Request equals full remaining stock → succeeds; stock becomes 0.
- Existing reservations supplied → preserved verbatim in returned reservations; stock taken as given.

## Test Execution

```bash
python -m pytest tests/ -v
```

Expected: all tests pass, covering scenarios 1–10 above. Each scenario maps to one or more assertions against the contract in [contracts/api.md](./contracts/api.md).
