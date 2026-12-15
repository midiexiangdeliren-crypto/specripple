# Data Model: In-Memory Stock Reservation

## Entities

### Stock

A mapping of SKU to available quantity.

| Field | Type | Constraints |
|-------|------|-------------|
| key (SKU) | `str` | Non-empty; must already exist in the caller's stock map to be reservable |
| value (quantity) | `int` | Non-negative integer; never becomes negative after processing (FR-003) |

Caller-supplied stock is copied on entry and never mutated (FR-007).

### Reservation Request

A single demand. Supplied by the caller as a tuple; treated as read-only.

| Field | Type | Constraints |
|-------|------|-------------|
| request_id | hashable (str recommended) | Unique among *successful* reservations; reused ids on retry are recognized, not re-executed |
| sku | `str` | Non-empty; must exist in stock, else `unknown_sku` |
| quantity | `int` | Positive integer; zero/negative/non-int → `invalid_request` |

### Reservation

A fulfilled demand, keyed uniquely by request identifier (at most one reservation per id).

| Field | Type | Constraints |
|-------|------|-------------|
| request_id | hashable | Primary key; a successful id maps to exactly one reservation (SC-002) |
| sku | `str` | SKU that was reserved |
| quantity | `int` | Positive; equals the quantity deducted from stock for that SKU |

Shape: `dict[request_id, (sku, quantity)]`. Pre-existing reservations supplied via `existing` are retained unchanged and reported together with new ones (FR-010).

### Outcome

One per submitted request, in input order (FR-009). Shape: `list[(request_id, status)]`.

| Status | Meaning | Stock effect |
|--------|---------|--------------|
| `reserved` | Quantity reserved successfully | Stock reduced by exactly `quantity` |
| `insufficient_stock` | Quantity exceeds remaining stock at processing time | None (no partial reservation, FR-004) |
| `already_handled` | request_id already has a successful reservation | None |
| `invalid_request` | Missing/empty SKU, or quantity zero/negative/non-integer | None |
| `unknown_sku` | SKU not present in the stock map | None |

## Relationships

- `Stock 1—* Reservation`: each reservation references exactly one SKU in stock.
- `Request 1—0..1 Reservation`: a request produces a reservation only with status `reserved`.
- `Request 1—1 Outcome`: every submitted request yields exactly one outcome (SC-003).

## State Transitions

Per request (evaluated in order):

```text
invalid_request (invalid sku/quantity)
  → terminal
unknown_sku (sku not in stock)
  → terminal
already_handled (request_id in reservation map with successful reservation)
  → terminal
insufficient_stock (quantity > remaining stock)
  → terminal
reserved
  → stock[sku] -= quantity; reservations[request_id] = (sku, quantity)
```

## Validation Rules (from requirements)

- FR-003: after any batch, every SKU's remaining stock ≥ 0.
- FR-004: insufficient requests reserve nothing (no partial stock).
- FR-005: a successfully handled request_id never reserves twice.
- FR-007: caller inputs byte-for-byte identical after the call.
- FR-008: invalid quantities rejected without affecting other requests.
- FR-009/FR-010: outcomes in input order; existing reservations preserved.
