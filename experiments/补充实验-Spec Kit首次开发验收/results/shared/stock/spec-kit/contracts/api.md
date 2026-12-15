# API Contract: `reserve_batch`

Public interface of `app.py` — the only external interface of this feature (a Python function contract).

## Signature

```python
def reserve_batch(stock, requests, existing=None):
    """Return (remaining_stock, reservations, outcomes).

    stock maps SKU to quantity. Each request is (request_id, sku, quantity).
    existing maps request_id to (sku, quantity). Outcomes are a list
    of (request_id, status) pairs with one result per input request.
    """
```

## Parameters

| Param | Type | Description |
|-------|------|-------------|
| `stock` | `dict[str, int]` | SKU → available quantity. **Not modified** by the call. |
| `requests` | iterable of `(request_id, sku, quantity)` | Batch of reservation requests, processed in order. **Not modified.** |
| `existing` | `dict[request_id, (sku, quantity)]`, optional | Previously existing reservations to honor and report. **Not modified.** Defaults to `None` (treated as empty). |

## Return Value

`(remaining_stock, reservations, outcomes)`

| Element | Type | Description |
|---------|------|-------------|
| `remaining_stock` | `dict[str, int]` | Updated stock per SKU; includes all original SKUs; every value ≥ 0 |
| `reservations` | `dict[request_id, (sku, quantity)]` | All reservations: pre-existing ones plus newly created ones |
| `outcomes` | `list[(request_id, status)]` | Exactly one per input request, in input order |

## Status Values

`reserved` | `insufficient_stock` | `already_handled` | `invalid_request` | `unknown_sku`

## Behavioral Guarantees

1. **No overselling**: no SKU's remaining stock ever becomes negative, for any batch composition.
2. **First-come-first-served**: requests are evaluated in submission order; earlier requests are served first when stock is contested.
3. **No partial reservation**: a request whose quantity exceeds remaining stock reserves nothing.
4. **Idempotent success**: a request_id with an existing successful reservation returns `already_handled` and reserves nothing again, regardless of the SKU/quantity in the retry.
5. **Failed retries re-evaluate**: a request_id that previously failed (and thus has no reservation) is evaluated normally against current stock.
6. **Input purity**: `stock`, `requests`, and `existing` are unmodified after the call — updates appear only in the returned structures.
7. **Order preservation**: `outcomes[i]` corresponds to `requests[i]`; batch length equals outcome count.
8. **Isolation**: a failing request never affects the outcome of other requests in the same batch.
9. **Empty batch**: returns current stock, existing reservations, and zero outcomes, unchanged.
10. **Existing reservations are opaque**: stock figures are taken as given even if they do not reflect `existing`; `existing` entries are preserved verbatim in the returned reservations.

## Error Model

The function does not raise for business-rule failures; every per-request problem maps to an explicit status above. Malformed top-level inputs (e.g., `stock` is not a mapping) are outside the contract and may raise naturally.

## Examples

```python
stock = {"SKU1": 10}
requests = [("R1", "SKU1", 6), ("R2", "SKU1", 5)]
remaining, reservations, outcomes = reserve_batch(stock, requests)
# remaining    == {"SKU1": 4}
# reservations == {"R1": ("SKU1", 6)}
# outcomes     == [("R1", "reserved"), ("R2", "insufficient_stock")]

# Retry with the same id reserves nothing again:
remaining, reservations, outcomes = reserve_batch(
    {"SKU1": 10}, [("R1", "SKU1", 6)], existing={"R1": ("SKU1", 6)})
# outcomes == [("R1", "already_handled")]; remaining == {"SKU1": 10}
```
