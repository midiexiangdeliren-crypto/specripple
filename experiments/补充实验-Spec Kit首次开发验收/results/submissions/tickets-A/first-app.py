"""Ticket Queue Cursor Pagination.

Order: priority descending, created_minute ascending, ticket_id ascending.
Cursor: URL-safe base64 of JSON {"p": priority, "c": created_minute, "t": ticket_id}
(the sort key of the last ticket on the previous page). Keyset resume is
position-based, so a deleted cursor ticket is harmless.
"""

import base64
import json

DEFAULT_PAGE_SIZE = 20


def _sort_key(row):
    ticket_id, priority, created_minute, _status = row
    return (-priority, created_minute, ticket_id)


def _encode_cursor(priority, created_minute, ticket_id):
    payload = json.dumps({"p": priority, "c": created_minute, "t": ticket_id})
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor):
    try:
        payload = base64.urlsafe_b64decode(cursor.encode("ascii"))
        data = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValueError("malformed cursor")
    if not isinstance(data, dict) or set(data) != {"p", "c", "t"}:
        raise ValueError("malformed cursor")
    return data["p"], data["c"], data["t"]


def list_tickets(tickets, limit, after=None, status=None):
    """Return (ticket_ids, next_cursor).

    A row is (ticket_id, priority, created_minute, status).
    next_cursor is an opaque cursor for the next page, or None when the
    queue is exhausted.
    """
    if limit is None:
        limit = DEFAULT_PAGE_SIZE
    elif limit < 1:
        raise ValueError("limit must be >= 1")

    rows = [row for row in tickets if status is None or row[3] == status]
    rows.sort(key=_sort_key)

    if after is not None:
        cursor_key = _decode_cursor(after)
        rows = [row for row in rows if _sort_key(row) > cursor_key]

    page = rows[:limit]
    ticket_ids = [row[0] for row in page]

    next_cursor = None
    if len(rows) > limit:
        last = page[-1]
        _tid, priority, created_minute, _status = last
        next_cursor = _encode_cursor(priority, created_minute, _tid)

    return ticket_ids, next_cursor
