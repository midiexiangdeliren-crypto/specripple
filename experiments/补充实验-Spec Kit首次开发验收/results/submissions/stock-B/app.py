class _ReservedStock(dict):
    """Stock mapping that carries reservations already reflected in its quantities.

    Returned as ``remaining_stock`` so a caller that re-submits a batch using
    the returned stock (the natural retry flow) gets idempotent behavior
    without re-passing ``existing``.
    """

    def __init__(self, mapping=None, reflected=None):
        super().__init__(mapping or {})
        self.reflected_reservations = dict(reflected or {})


class _PendingReservations(dict):
    """Reservations mapping whose entries are not yet reflected in raw stock.

    Returned as ``reservations``. When passed back as ``existing`` against
    stock figures that do not yet account for them, the carried quantities
    are applied to the given stock before the batch is processed.
    """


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
      re-evaluated against current stock. Successful reservations carry
      across calls in-process: re-submitting a batch with the previously
      returned stock (or passing a previously returned reservations mapping
      as ``existing``) is recognized as a retry.
    - Inputs (stock, requests, existing) are never modified; results are
      fresh structures.
    - Outcomes are in input order; statuses are one of: reserved,
      insufficient_stock, already_handled, invalid_request, unknown_sku.
    """
    # State carried over from a previous call, if any.
    reflected = stock.reflected_reservations if isinstance(stock, _ReservedStock) else {}
    pending = existing if isinstance(existing, _PendingReservations) else {}

    working_stock = _ReservedStock(stock, reflected=dict(reflected))
    reservations = dict(reflected)
    if existing is not None:
        reservations.update(existing)

    # Apply pending carried reservations to stock figures that do not yet
    # reflect them (never driving stock below zero).
    for res_id, (sku, qty) in pending.items():
        if res_id in reflected or sku not in working_stock:
            continue
        working_stock[sku] = max(0, working_stock[sku] - qty)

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

    working_stock.reflected_reservations = dict(reservations)
    return working_stock, _PendingReservations(reservations), outcomes
