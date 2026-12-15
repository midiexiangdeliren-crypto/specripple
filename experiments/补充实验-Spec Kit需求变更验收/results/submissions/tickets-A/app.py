"""Ticket Queue Cursor Pagination.

Order (default): priority descending, created_minute ascending, ticket_id ascending.
Order (newest_first=True): priority descending, created_minute descending,
ticket_id ascending (the tie-break direction never changes).
Cursor: URL-safe base64 of JSON {"p": priority, "c": created_minute,
"t": ticket_id, "nf": newest_first} — the ordering-specific sort key of the
last ticket on the previous page. Decoding a cursor without an "nf" field
treats it as newest_first=False (pre-change cursors stay valid for
default-ordering requests). Keyset resume is position-based, so a deleted
cursor ticket is harmless, and a cursor whose recorded ordering disagrees
with the request's flag is rejected.
"""

import base64
import json

DEFAULT_PAGE_SIZE = 20


def _sort_key(row, newest_first=False):
    ticket_id, priority, created_minute, _status = row
    if newest_first:
        return (-priority, -created_minute, ticket_id)
    return (-priority, created_minute, ticket_id)


def _encode_cursor(priority, created_minute, ticket_id, newest_first=False):
    payload = json.dumps(
        {"p": priority, "c": created_minute, "t": ticket_id, "nf": newest_first}
    )
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor):
    try:
        payload = base64.urlsafe_b64decode(cursor.encode("ascii"))
        data = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValueError("malformed cursor")
    if not isinstance(data, dict) or set(data) not in (
        {"p", "c", "t"},
        {"p", "c", "t", "nf"},
    ):
        raise ValueError("malformed cursor")
    newest_first = data.get("nf", False)
    if not isinstance(newest_first, bool):
        raise ValueError("malformed cursor")
    return data["p"], data["c"], data["t"], newest_first


def list_tickets(tickets, limit, after=None, status=None, *, newest_first=False):
    """Return (ticket_ids, next_cursor).

    A row is (ticket_id, priority, created_minute, status).
    With newest_first=True, tickets of the same priority are ordered by
    newest creation minute first; priority stays descending and full ties
    still resolve by ticket_id ascending. next_cursor is an opaque cursor
    for the next page in the same ordering, or None when the queue is
    exhausted.
    """
    if limit is None:
        limit = DEFAULT_PAGE_SIZE
    elif limit < 1:
        raise ValueError("limit must be >= 1")

    rows = [row for row in tickets if status is None or row[3] == status]
    rows.sort(key=lambda row: _sort_key(row, newest_first))

    if after is not None:
        cursor_p, cursor_c, cursor_t, cursor_nf = _decode_cursor(after)
        if cursor_nf != newest_first:
            raise ValueError("cursor ordering mismatch")
        cursor_key = _sort_key((cursor_t, cursor_p, cursor_c, None), cursor_nf)
        rows = [row for row in rows if _sort_key(row, newest_first) > cursor_key]

    page = rows[:limit]
    ticket_ids = [row[0] for row in page]

    next_cursor = None
    if len(rows) > limit:
        last = page[-1]
        next_cursor = _encode_cursor(*_sort_key(last, newest_first), newest_first)

    return ticket_ids, next_cursor
