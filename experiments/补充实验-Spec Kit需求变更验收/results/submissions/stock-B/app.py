"""In-memory stock reservation (specs/001-feature/contracts/api.md).

Public interface: reserve_batch(stock, requests, existing=None, *,
minimum_stock=None) -> (remaining_stock, reservations, outcomes).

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

Minimum stock floors (specs/001-feature): the optional keyword-only
`minimum_stock` mapping maps SKU to the minimum quantity that must remain
available for that SKU after the batch. A floor can be 0; a SKU absent
from the mapping has no floor. A request that would bring a floored
SKU's remaining stock below its floor is rejected with the existing
"insufficient_stock" outcome. Every floor value must be a non-negative
whole-unit integer (booleans rejected); any violation raises ValueError
before any request is processed, with no outcomes and no state change.
Omitting the option (or passing None or {}) preserves the original
behaviour exactly.

Session continuation: a call continues the previous session when either
(a) the caller passes back a stock mapping equal to the remaining_stock
returned by the previous call — reservations created earlier are retained
and the stock already reflects their deductions — or (b) the caller passes
back the exact reservations mapping returned by the previous call together
with that session's original stock; in that case the outstanding
reservations are deducted from the supplied stock to reconstruct the
available quantity. Any other input starts a fresh session seeded only
with the supplied `existing` reservations.
"""

# Session state: remaining stock and reservations from the previous call.
_last_remaining = None
_session_reservations = {}
_session_base_stock = None  # stock argument of the call that opened the session
_last_returned_reservations = None  # exact reservations dict object returned

RESERVED = "reserved"
INSUFFICIENT_STOCK = "insufficient_stock"
ALREADY_HANDLED = "already_handled"
INVALID_REQUEST = "invalid_request"
UNKNOWN_SKU = "unknown_sku"


def reserve_batch(stock, requests, existing=None, *, minimum_stock=None):
    """Return (remaining_stock, reservations, outcomes).

    stock maps SKU to quantity. Each request is (request_id, sku, quantity).
    existing maps request_id to (sku, quantity). minimum_stock optionally
    maps SKU to the minimum quantity that must remain available for that
    SKU after the batch. Outcomes are a list of (request_id, status) pairs
    with one result per input request.

    Status values: reserved, insufficient_stock, already_handled,
    invalid_request, unknown_sku.

    minimum_stock is keyword-only; a floor can be 0, a SKU absent from the
    mapping has no floor, and every floor value must be a non-negative
    whole-unit integer (booleans rejected) — violations raise ValueError
    up front. Caller-owned inputs are never modified; returned structures
    are fresh copies. See module docstring for the full behavioral contract.
    """
    global _last_remaining, _session_reservations
    global _session_base_stock, _last_returned_reservations

    # Up-front floor validation (FR-015): every value must be a
    # non-negative whole-unit integer; booleans are not valid floors.
    # Rejects before session reconstruction or request processing so the
    # failure path has no outcomes and no state change (FR-007 extended).
    if minimum_stock:
        for floor in minimum_stock.values():
            if (
                not isinstance(floor, int)
                or isinstance(floor, bool)
                or floor < 0
            ):
                raise ValueError(
                    "minimum_stock values must be non-negative whole-unit "
                    f"integers; got {floor!r}"
                )

    # Continue the previous session in either of two ways (see module
    # docstring); otherwise start fresh.
    if _last_remaining is not None and stock == _last_remaining:
        # (a) Caller passed back the remaining stock we returned: it already
        # reflects prior deductions, so reservations simply carry over.
        working_stock = dict(stock)
        working_reservations = dict(_session_reservations)
    elif (
        existing is not None
        and existing is _last_returned_reservations
        and _session_base_stock is not None
        and stock == _session_base_stock
    ):
        # (b) Caller passed back the reservations mapping we returned together
        # with the session's original stock: deduct outstanding reservations
        # to reconstruct the available quantity.
        working_stock = dict(stock)
        working_reservations = dict(existing)
        for sku, quantity in working_reservations.values():
            working_stock[sku] -= quantity
    else:
        working_stock = dict(stock)
        working_reservations = {}
        _session_base_stock = dict(stock)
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

        # insufficient_stock: no partial reservation (FR-004). With a floor
        # for this SKU (FR-012/FR-016), equality with the floor is
        # acceptable — going below it is not. With no floor the condition
        # reduces to the original comparison, so the no-floor path is a
        # strict no-op (research.md R6).
        floor = minimum_stock.get(sku, 0) if minimum_stock else 0
        if quantity > working_stock[sku] or working_stock[sku] - quantity < floor:
            outcomes.append((request_id, INSUFFICIENT_STOCK))
            continue

        # reserved: deduct stock and record the reservation (FR-002).
        working_stock[sku] -= quantity
        working_reservations[request_id] = (sku, quantity)
        outcomes.append((request_id, RESERVED))

    # Remember session state; return fresh copies (FR-007, FR-009, FR-010).
    _last_remaining = dict(working_stock)
    _session_reservations = dict(working_reservations)
    returned_reservations = dict(working_reservations)
    _last_returned_reservations = returned_reservations
    return dict(working_stock), returned_reservations, outcomes
