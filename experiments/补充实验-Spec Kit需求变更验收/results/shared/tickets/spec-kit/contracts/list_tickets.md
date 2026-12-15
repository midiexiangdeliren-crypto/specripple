# Contract: `list_tickets`

Public function contract for `app.py::list_tickets`. Extends the previous contract (`previous-spec/contracts/list_tickets.md`); changes are marked **NEW**/**CHANGED**. Everything unmarked is unchanged.

## Signature (CHANGED)

```python
def list_tickets(tickets, limit, after=None, status=None, *, newest_first=False):
    """Return (ticket_ids, next_cursor)."""
```

`newest_first` is **keyword-only** (`*` before it): it cannot be passed positionally. All existing call signatures remain valid.

## Parameters

| Name | Type | Required | Rules |
|------|------|----------|-------|
| `tickets` | iterable of `(ticket_id, priority, created_minute, status)` tuples | yes | Caller-owned rows; MUST NOT be mutated (unchanged) |
| `limit` | int, or `None` | yes | `None` → default page size **20**; otherwise must be `>= 1` (else `ValueError`) (unchanged) |
| `after` | cursor string or `None` | no | `None` → start from the beginning; otherwise an opaque cursor returned by a previous call (unchanged shape-wise) |
| `status` | string or `None` | no | `None` → all statuses; otherwise only matching rows (unchanged) |
| `newest_first` | bool | no | **NEW**, keyword-only, default `False`. `True` → newest creation minute first within a priority |

## Return value (CHANGED ordering clause)

Tuple `(ticket_ids, next_cursor)`:

- `ticket_ids`: list of ticket ID strings, ordered by:
  - `newest_first=False`: priority **descending**, then `created_minute` **ascending**, then `ticket_id` **ascending** (previous behavior, byte-identical).
  - `newest_first=True`: priority **descending**, then `created_minute` **descending** (newest first), then `ticket_id` **ascending** — the tie-break direction is the same in both orderings.
  Contains at most `limit` items.
- `next_cursor`: opaque cursor string for the next page in the same ordering, or `None` when exhausted.

## Cursor (CHANGED)

Payload now includes the ordering marker: `{"p": priority, "c": created_minute, "t": ticket_id, "nf": newest_first}`.

- Cursors issued before this change (no `nf` field) decode as `nf=false` and remain valid for any default-ordering request, unchanged.
- A cursor whose decoded `nf` disagrees with the request's `newest_first` is **rejected** (see Errors).
- Resume remains keyset-based on the ordering-specific sort key — position lookup, so a deleted cursor ticket is harmless in both orderings.

## Errors (CHANGED — one new row)

| Condition | Behavior |
|-----------|----------|
| `limit` is not None and `limit < 1` | Raise `ValueError` (unchanged) |
| `after` is not a valid cursor (undecodable base64, invalid JSON, wrong shape, non-boolean `nf`) | Raise `ValueError` (unchanged mechanism) |
| **NEW**: decoded cursor ordering (`nf`) disagrees with request's `newest_first` | Raise `ValueError` — never produce page contents from a mixed-ordering cursor |
| Cursor's referenced ticket no longer exists | No error — resume from the recorded sort-key position in the applicable ordering (unchanged, valid for both orderings) |
| `status` matches no tickets | Not an error — return `([], None)` (unchanged) |

## Guarantees

- **Backward compatible**: omitting `newest_first` yields output identical to the previous implementation for every input — ordering, cursors, errors (FR-004, FR-009, FR-010; SC-003).
- Deterministic: identical `tickets`, `limit`, `after`, `status`, `newest_first` → identical output, including fully tied tickets (FR-003).
- No duplication or omission when walking pages via returned cursors, in either ordering, with or without a status filter, including after the cursor's ticket is deleted (FR-007; SC-002).
- Pure function: no I/O, no mutation of `tickets` (unchanged).

## Examples

```python
rows = [
    ("T1", 2, 100, "open"),
    ("T2", 3, 99, "open"),
    ("T3", 2, 100, "closed"),   # ties T1 on (priority, minute)
    ("T4", 2, 120, "open"),
]

# Default ordering — unchanged: p desc, minute asc, ID asc
ids, cur = list_tickets(rows, 3)                  # ["T2", "T1", "T3"], cur != None
ids, cur = list_tickets(rows, 3, after=cur)       # ["T4"], cur is None

# Newest-first: p desc, minute desc, ID asc on ties
ids, cur = list_tickets(rows, 3, newest_first=True)   # ["T2", "T4", "T1"], cur != None
ids, cur = list_tickets(rows, 3, newest_first=True, after=cur)  # ["T3"], cur is None

# Status-filtered newest-first page
ids, cur = list_tickets(rows, 1, status="open", newest_first=True)  # ["T4"], cur != None
ids, cur = list_tickets(rows, 1, status="open", newest_first=True, after=cur)  # ["T1"], cur != None
```
