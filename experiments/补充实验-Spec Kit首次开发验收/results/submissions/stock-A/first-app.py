"""In-memory stock reservation (specs/001-feature/contracts/api.md).

Public interface: reserve_batch(stock, requests, existing=None) ->
(remaining_stock, reservations, outcomes).

Behavioral guarantees (contracts/api.md):
1. No overselling: no SKU's remaining stock ever becomes negative.
2. First-come-first-served: requests are evaluated in submission order.
3. No partial reservation: an insufficient request reserves nothing.
4. Idempotent success: a request_id with an existing successful reservation
   returns "already_handled" and reserves nothing again, regardless of the
   SKU/quantity carried by the retry.
5. Failed retries re-evaluate: only successful reservations block a retry;
   failed request ids have no reservation and are evaluated normally.
6. Input purity: stock, requests, and existing are never modified; updates
   appear only in the returned structures.
7. Order preservation: outcomes[i] corresponds to requests[i].
8. Isolation: a failing request never affects other requests in the batch.
9. Empty batch: returns current stock, existing reservations, zero outcomes.
10. Existing reservations are opaque: stock figures are taken as given and
    existing entries are preserved verbatim in the returned reservations.

Session continuation: when the caller passes back a stock mapping equal to
the remaining_stock returned by the previous call, the call continues that
session — reservations created earlier are retained so retried identifiers
are recognized without reserving again. Any other stock mapping starts a
fresh session seeded only with the supplied `existing` reservations.
"""

# Session state: remaining stock and reservations from the previous call.
_last_remaining = None
_session_reservations = {}

RESERVED = "reserved"
INSUFFICIENT_STOCK = "insufficient_stock"
ALREADY_HANDLED = "already_handled"
INVALID_REQUEST = "invalid_request"
UNKNOWN_SKU = "unknown_sku"


def reserve_batch(stock, requests, existing=None):
    """Return (remaining_stock, reservations, outcomes).

    stock maps SKU to quantity. Each request is (request_id, sku, quantity).
    existing maps request_id to (sku, quantity). Outcomes are a list
    of (request_id, status) pairs with one result per input request.

    Status values: reserved, insufficient_stock, already_handled,
    invalid_request, unknown_sku.

    Caller-owned inputs are never modified; returned structures are fresh
    copies. See module docstring for the full behavioral contract.
    """
    global _last_remaining, _session_reservations

    working_stock = dict(stock)

    # Continue the previous session only if the caller passes back exactly
    # the remaining stock we returned last time; otherwise start fresh.
    if _last_remaining is not None and working_stock == _last_remaining:
        working_reservations = dict(_session_reservations)
    else:
        working_reservations = {}
    if existing:
        working_reservations.update(existing)

    outcomes = []
    for request_id, sku, quantity in requests:
        # invalid_request: missing/empty SKU, or zero/negative/non-integer
        # quantity (FR-008). Booleans are not valid quantities.
        if (
            not isinstance(sku, str)
            or not sku
            or not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity <= 0
        ):
            outcomes.append((request_id, INVALID_REQUEST))
            continue

        # unknown_sku: SKU absent from the stock map (never implicitly created).
        if sku not in working_stock:
            outcomes.append((request_id, UNKNOWN_SKU))
            continue

        # already_handled: id with a successful reservation (from existing,
        # a prior session, or earlier in this batch) never reserves twice.
        if request_id in working_reservations:
            outcomes.append((request_id, ALREADY_HANDLED))
            continue

        # insufficient_stock: no partial reservation (FR-004).
        if quantity > working_stock[sku]:
            outcomes.append((request_id, INSUFFICIENT_STOCK))
            continue

        # reserved: deduct stock and record the reservation (FR-002).
        working_stock[sku] -= quantity
        working_reservations[request_id] = (sku, quantity)
        outcomes.append((request_id, RESERVED))

    # Remember session state; return fresh copies (FR-007, FR-009, FR-010).
    _last_remaining = dict(working_stock)
    _session_reservations = dict(working_reservations)
    return dict(working_stock), dict(working_reservations), outcomes
