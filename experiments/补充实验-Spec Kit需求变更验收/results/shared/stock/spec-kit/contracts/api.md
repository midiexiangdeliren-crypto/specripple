# API Contract: `reserve_batch` (amended for `minimum_stock`)

Amends [previous-spec/contracts/api.md](<../../../../../../补充实验-Spec Kit首次开发验收/results/shared/stock/spec-kit/contracts/api.md>) — the public interface of `app.py`. Everything not shown here is unchanged; all ten prior behavioral guarantees hold.

## Signature (amended)

```python
def reserve_batch(stock, requests, existing=None, *, minimum_stock=None):
    """Return (remaining_stock, reservations, outcomes).

    stock maps SKU to quantity. Each request is (request_id, sku, quantity).
    existing maps request_id to (sku, quantity). minimum_stock optionally
    maps SKU to the minimum quantity that must remain available for that
    SKU after the batch. Outcomes are a list of (request_id, status) pairs
    with one result per input request.
    """
```

## Parameters (amended)

| Param | Type | Description |
|-------|------|-------------|
| `stock` | `dict[str, int]` | SKU → available quantity. **Not modified.** |
| `requests` | iterable of `(request_id, sku, quantity)` | Batch of reservation requests, processed in order. **Not modified.** |
| `existing` | `dict[request_id, (sku, quantity)]`, optional | Previously existing reservations. **Not modified.** |
| `minimum_stock` | `dict[str, int]`, keyword-only, optional | SKU → floor (minimum remaining quantity). SKU absent → no floor. **Not modified.** Defaults to `None` (no floors). |

## Return Value

Unchanged: `(remaining_stock, reservations, outcomes)`.

## Status Values

Unchanged: `reserved` | `insufficient_stock` | `already_handled` | `invalid_request` | `unknown_sku`

## New and Amended Behavioral Guarantees

11. **Floors honored**: for each SKU in `minimum_stock`, a request is accepted only if `remaining_stock[sku] - quantity >= minimum_stock[sku]` after processing everything before it; otherwise the request is rejected with `insufficient_stock` and reserves nothing. No floored SKU's remaining stock ends below its floor.
12. **Floor zero**: a floor of `0` is valid and permits full depletion — behaviour reduces to the original non-negativity rule.
13. **Absent SKU, absent floor**: SKUs not in `minimum_stock` behave exactly as before (non-negativity only). Floor entries for SKUs not in `stock` are permitted but inert.
14. **Up-front floor validation**: every value in `minimum_stock` must be a non-negative integer (booleans rejected). Any violation raises `ValueError` before any request is processed — no outcomes, no state change.
15. **Backward compatibility**: omitting `minimum_stock` (or passing `None`/`{}`) yields behaviour identical to the pre-amendment contract, including all previous guarantees.

Prior guarantees 1–10 (no overselling, FCFS, no partial reservation, idempotent success, failed retries re-evaluate, input purity, order preservation, isolation, empty batch, opaque existing reservations) are unchanged and extend to `minimum_stock` as a caller-owned input under guarantee 6.

## Error Model

Unchanged rule plus one addition: business-rule failures map to per-request statuses; malformed top-level inputs may raise naturally. **New**: an invalid `minimum_stock` mapping (negative, fractional, or non-integer floor, or booleans) raises `ValueError` before processing.

## Examples

```python
# Floor honored:
stock = {"SKU1": 10}
remaining, reservations, outcomes = reserve_batch(
    stock, [("R1", "SKU1", 6)], minimum_stock={"SKU1": 3})
# remaining == {"SKU1": 4}; outcomes == [("R1", "reserved")]   # 4 >= 3

# Floor breach → existing insufficient_stock outcome:
remaining, reservations, outcomes = reserve_batch(
    {"SKU1": 10}, [("R1", "SKU1", 8)], minimum_stock={"SKU1": 3})
# remaining == {"SKU1": 10}; outcomes == [("R1", "insufficient_stock")]  # 2 < 3

# Floor zero allows full depletion; absent SKU unfloored:
reserve_batch({"A": 5, "B": 5}, [("R1", "A", 5)], minimum_stock={"A": 0})
# outcomes == [("R1", "reserved")]; remaining == {"A": 0, "B": 5}

# Invalid floor rejected up front:
reserve_batch({"SKU1": 10}, [("R1", "SKU1", 1)], minimum_stock={"SKU1": -1})
# raises ValueError; no outcomes produced

# Option omitted → original behaviour:
reserve_batch({"SKU1": 10}, [("R1", "SKU1", 6)])
# remaining == {"SKU1": 4}; outcomes == [("R1", "reserved")]
```
