import base64
import json


DEFAULT_PAGE_SIZE = 20

_CURSOR_KEYS = {"p", "c", "t"}


def _sort_key(row):
    """Canonical ascending sort key: (-priority, created_minute, ticket_id)."""
    ticket_id, priority, created_minute, _status = row
    return (-priority, created_minute, ticket_id)


def _encode_cursor(priority, created_minute, ticket_id):
    payload = json.dumps({"p": priority, "c": created_minute, "t": ticket_id})
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor):
    """Decode a cursor into its sort-key tuple; raise ValueError if malformed."""
    try:
        payload = base64.urlsafe_b64decode(cursor.encode("ascii"))
        data = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("malformed cursor: undecodable base64 or invalid JSON")
    if not isinstance(data, dict) or set(data.keys()) != _CURSOR_KEYS:
        raise ValueError("malformed cursor: wrong shape")
    return (-data["p"], data["c"], data["t"])


def list_tickets(tickets, limit, after=None, status=None):
    """Return (ticket_ids, next_cursor).

    A row is (ticket_id, priority, created_minute, status).
    The cursor is the ID of the last ticket from the previous page,
    or None if there is no next page.
    """
    if limit is None:
        limit = DEFAULT_PAGE_SIZE
    if not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be an integer >= 1, or None for the default page size")

    rows = [row for row in tickets if status is None or row[3] == status]
    rows.sort(key=_sort_key)

    if after is None:
        cursor_key = None
    else:
        cursor_key = _decode_cursor(after)

    if cursor_key is None:
        page = rows[:limit]
    else:
        page = [row for row in rows if _sort_key(row) > cursor_key][:limit]

    ids = [row[0] for row in page]

    next_cursor = None
    if page:
        last_key = _sort_key(page[-1])
        if any(_sort_key(row) > last_key for row in rows):
            ticket_id, priority, created_minute, _status = page[-1]
            next_cursor = _encode_cursor(priority, created_minute, ticket_id)

    return ids, next_cursor
