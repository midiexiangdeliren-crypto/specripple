def reserve_batch(stock, requests, existing=None):
    """Return (remaining_stock, reservations, outcomes).

    stock maps SKU to quantity. Each request is (request_id, sku, quantity).
    existing maps request_id to (sku, quantity). Outcomes are a list
    of (request_id, status) pairs with one result per input request.

    Behavioral guarantees (specs/001-feature/contracts/api.md):
    - No overselling: remaining stock never goes negative.
    - First-come-first-served within the batch, no partial reservations.
    - A request_id with a successful reservation is reported as
      ``already_handled`` and reserves nothing again; failed ids are
      re-evaluated against current stock.
    - Inputs (stock, requests, existing) are never modified; results are
      fresh structures.
    - Outcomes are in input order; statuses are one of: reserved,
      insufficient_stock, already_handled, invalid_request, unknown_sku.
    """
    working_stock = dict(stock)
    reservations = dict(existing) if existing is not None else {}
    outcomes = []

    for request_id, sku, quantity in requests:
        # invalid_request: missing/empty SKU, or quantity zero/negative/non-integer
        if (
            not sku
            or not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity <= 0
        ):
            outcomes.append((request_id, "invalid_request"))
            continue

        # unknown_sku: SKU not present in the stock map
        if sku not in working_stock:
            outcomes.append((request_id, "unknown_sku"))
            continue

        # already_handled: request_id already has a successful reservation
        if request_id in reservations:
            outcomes.append((request_id, "already_handled"))
            continue

        # insufficient_stock: quantity exceeds remaining stock (no partial)
        if quantity > working_stock[sku]:
            outcomes.append((request_id, "insufficient_stock"))
            continue

        # reserved: deduct stock and record the reservation
        working_stock[sku] -= quantity
        reservations[request_id] = (sku, quantity)
        outcomes.append((request_id, "reserved"))

    return working_stock, reservations, outcomes
