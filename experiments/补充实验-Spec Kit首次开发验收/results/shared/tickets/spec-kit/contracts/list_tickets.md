# Contract: `list_tickets`

Public function contract for `app.py::list_tickets`. This is the only external interface of the feature.

## Signature

```python
def list_tickets(tickets, limit, after=None, status=None):
    """Return (ticket_ids, next_cursor)."""
```

## Parameters

| Name | Type | Required | Rules |
|------|------|----------|-------|
| `tickets` | iterable of `(ticket_id, priority, created_minute, status)` tuples | yes | Caller-owned rows; MUST NOT be mutated by the function |
| `limit` | int, or `None` | yes | `None` → default page size **20**; otherwise must be `>= 1` (else `ValueError`) |
| `after` | cursor string or `None` | no | `None` → start from the beginning of the queue; otherwise an opaque cursor returned by a previous call |
| `status` | string or `None` | no | `None` → all statuses; otherwise only rows whose status equals this value are included |

## Return value

Tuple `(ticket_ids, next_cursor)`:

- `ticket_ids`: list of ticket ID strings, ordered by priority **descending**, then `created_minute` **ascending**, then `ticket_id` **ascending** (total deterministic order). Contains at most `limit` items.
- `next_cursor`: opaque cursor string for the next page, or `None` when the queue is exhausted (no further tickets after this page).

## Errors

| Condition | Behavior |
|-----------|----------|
| `limit` is not None and `limit < 1` | Raise `ValueError` |
| `after` is not a valid cursor (undecodable base64, invalid JSON, wrong shape) | Raise `ValueError` (FR-009) |
| Cursor's referenced ticket no longer exists | No error — resume from the recorded sort-key position (FR-010) |
| `status` matches no tickets | Not an error — return `([], None)` (FR-006, spec assumption) |

## Guarantees

- Deterministic: identical `tickets`, `limit`, `after`, `status` → identical output (FR-004), including fully tied tickets.
- No duplication or omission when walking pages via returned cursors (FR-012, FR-010).
- New tickets arriving between page requests do not cause duplicates or omissions relative to cursor positions (spec edge case).
- Pure function: no I/O, no mutation of `tickets`.

## Example

```python
rows = [
    ("T1", 2, 100, "open"),
    ("T2", 3, 99, "open"),
    ("T3", 2, 100, "closed"),   # tie with T1; T3 > T1 by ID
]
ids, cur = list_tickets(rows, 2)                 # ["T2", "T1"], cur != None
ids, cur = list_tickets(rows, 2, after=cur)      # ["T3"], cur is None
ids, cur = list_tickets(rows, 2, status="open")  # ["T2", "T1"], cur is None
```
