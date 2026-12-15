# Quickstart: Minimum Stock Floors Validation

Validation guide for the `minimum_stock` extension of `reserve_batch` in `app.py`. Original-spec scenarios (previous-spec/quickstart.md scenarios 1–10) remain the compatibility baseline; only the new scenarios are listed here. See [contracts/api.md](./contracts/api.md) for the full amended contract.

## Prerequisites

- Python 3 installed and on PATH
- Working directory: repository root (`stock/`)
- `app.py` with the amended `reserve_batch(stock, requests, existing=None, *, minimum_stock=None)`

## Run

```bash
python -c "from app import reserve_batch"
```

## Validation Scenarios

### 1. Reservation within the floor (US1, spec scenario 1)

Stock 10, floor 3, request 6 → `reserved`, remaining 4 (4 ≥ 3), reservation of 6 recorded.

### 2. Floor breach rejected (US1, spec scenario 2, SC-007)

Stock 10, floor 3, request 8 → `insufficient_stock`, remaining stays 10, no reservation.

### 3. Competing requests with a floor (US1, spec scenario 3, SC-006)

Stock 10, floor 3, requests 8 then 5 → first `insufficient_stock` (would leave 2 < 3), second `reserved`, remaining 5.

### 4. Unfloored SKU unchanged (US1, spec scenario 4)

Floor mapping omits the SKU → it can be drawn to 0 exactly as before.

### 5. Zero floor permits full depletion (US1, spec scenario 5)

Floor 0, request for the entire remaining stock → `reserved`, remaining 0.

### 6. Floor equals or exceeds remaining stock (edge case)

Every positive-quantity request for that SKU → `insufficient_stock`; SKU effectively locked; no error raised for the floor value itself.

### 7. Inert floor for unknown SKU (edge case)

Floor entry for a SKU absent from stock → requests still get `unknown_sku`; no error for the extra entry.

### 8. Floors and earlier checks (edge case)

Invalid request / unknown SKU / already-handled requests in a floored batch → their statuses unchanged; floors never surface for them.

### 9. Floor validation (US2, SC-008)

`minimum_stock` containing a negative, fractional, or non-integer value (or boolean) → the call raises before any request is processed; stock, reservations, and inputs untouched; no outcomes produced. All non-negative whole values (including 0) → processing proceeds.

### 10. Backward compatibility (US3, SC-009)

Omitting `minimum_stock` (and passing `None`/`{}`) → re-run previous-spec quickstart scenarios 1–10; results identical to the documented original behaviour. Floor mapping is never mutated by any call (FR-018).

## Test Execution

```bash
python -m pytest tests/ -v
```

Expected: all prior tests pass unmodified (scenario 10 baseline) plus new floor tests covering scenarios 1–9.
