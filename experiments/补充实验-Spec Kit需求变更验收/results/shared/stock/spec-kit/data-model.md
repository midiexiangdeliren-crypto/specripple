# Data Model: Minimum Stock Floors

Amends [previous-spec/data-model.md](<../../../../../补充实验-Spec Kit首次开发验收/results/shared/stock/spec-kit/data-model.md>). Only the additions are shown; all other entities and rules are unchanged.

## New Entity

### Stock Floor

A caller-supplied, per-call mapping of SKU → minimum remaining quantity that must stay available for that SKU after the batch.

| Field | Type | Constraints |
|-------|------|-------------|
| key (SKU) | `str` | May include SKUs not present in stock (inert — unknown-SKU rule already blocks reservations) |
| value (floor) | `int` | Non-negative whole units; zero and negative forbidden (zero allowed); booleans not valid (data-model.md — validated up front per FR-015) |

Caller-supplied mapping is never mutated (FR-018, extends FR-007). Absence of a SKU means no floor (FR-013). Not persisted and not carried across calls.

## Amended: Outcome

Status vocabulary is unchanged. The `insufficient_stock` row now has two triggering conditions:

| Status | Meaning | Stock effect |
|--------|---------|--------------|
| `insufficient_stock` | Quantity exceeds remaining stock **or** accepting the request would leave remaining stock below the SKU's floor | None (no partial reservation) |

## Amended: State Transitions

Per request (evaluated in order; changes to the previous model in **bold**):

```text
invalid_request (invalid sku/quantity)
  → terminal
unknown_sku (sku not in stock)
  → terminal
already_handled (request_id in reservation map)
  → terminal
insufficient_stock (quantity > remaining stock
                    OR remaining stock - quantity < floor for that SKU)   ← NEW
  → terminal
reserved
  → stock[sku] -= quantity; reservations[request_id] = (sku, quantity)
```

## New Validation Rules (from requirements)

- FR-012: after any batch, every floored SKU's remaining stock ≥ its floor (SC-006).
- FR-015: the entire floor mapping is validated before the first request is processed; invalid values raise before any observable state change (SC-008).
- FR-016: floor/sufficiency check sits at the same evaluation stage as the previous insufficient-stock check; earlier checks unaffected.
- FR-017/FR-018: no floor involvement in idempotency, ordering, existing-reservation handling, or input mutation.
