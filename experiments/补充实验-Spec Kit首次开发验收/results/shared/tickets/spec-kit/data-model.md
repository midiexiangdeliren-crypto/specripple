# Data Model: Ticket Queue Cursor Pagination

## Entities

### Ticket (input row)

Supplied by the caller as a tuple; not owned by this module.

| Field | Type | Constraints |
|-------|------|-------------|
| `ticket_id` | string | Unique, stable; final tie-break key |
| `priority` | integer-like (comparable) | Higher value = more urgent; sorted descending |
| `created_minute` | integer | Minute-granularity creation time; sorted ascending |
| `status` | string | From caller-known set; filterable |

Validation rules: none enforced on row contents by this module (data is caller-owned); `status` filter compares by equality.

### Sort key (derived)

`(-priority, created_minute, ticket_id)` — ascending comparison of this tuple defines the total order (FR-001, FR-002, FR-005).

### Page (return value)

| Field | Type | Rules |
|-------|------|-------|
| ticket list | list of `ticket_id` (strings), in queue order | Contiguous slice of the ordered (and optionally status-filtered) queue; each ticket appears once across all pages (FR-012) |
| next cursor | cursor string or `None` | `None` (absent) when the page ends the queue (FR-003, FR-008) |

### Cursor

Opaque URL-safe base64 string encoding JSON `{"p": priority, "c": created_minute, "t": ticket_id}` — the sort-key tuple of the last ticket on the previous page.

- Resume semantics: include rows with sort key strictly greater than the cursor key (keyset pagination).
- Malformed (undecodable / wrong shape): rejected with `ValueError` (FR-009).
- Referenced ticket deleted: harmless — resume is by recorded key, not row lookup (FR-010).

## State transitions

No persistent state; pure function. The only "transition" is the walk: page N's next-cursor → page N+1's `after` argument, until a page returns `None` cursor (end of queue).

## Invariants

- Ordering across concatenated pages is strictly increasing in sort key (SC-001).
- Concatenation of all pages is a permutation of the filtered set (SC-003).
- Identical inputs + identical requests → identical outputs, always (SC-002); guaranteed by the total order and no reliance on input order.
