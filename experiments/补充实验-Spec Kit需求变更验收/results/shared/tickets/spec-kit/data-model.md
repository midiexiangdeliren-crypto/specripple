# Data Model: Newest-First Ordering Option for Ticket Queue

Extends the previous feature's data model (`previous-spec/data-model.md`); only deltas are shown. Unchanged entities (Ticket input row, Page) keep their previous definitions.

## Entities

### Ticket (input row)

Unchanged: `(ticket_id, priority, created_minute, status)` with unique stable `ticket_id`, higher priority = more urgent, minute-granularity `created_minute`, caller-known `status`.

### Sort keys (derived, ordering-specific)

| Ordering | Sort key (ascending comparison) | FR |
|----------|---------------------------------|-----|
| default (`newest_first=False`) | `(-priority, created_minute, ticket_id)` | FR-004 (unchanged) |
| newest-first (`newest_first=True`) | `(-priority, -created_minute, ticket_id)` | FR-002, FR-003 |

Both keys are total orders; in the newest-first key the ticket-ID component stays ascending, so ties on priority and creation minute resolve identically under both orderings.

### Page (return value)

Unchanged: list of ticket IDs in queue order + next cursor or `None`.

### Cursor (changed)

Opaque URL-safe base64 string encoding JSON:

```json
{"p": priority, "c": created_minute, "t": ticket_id, "nf": newest_first}
```

- `nf` records the ordering the cursor was produced for (new, FR-005).
- **Decode rule**: missing `nf` → interpreted as `false` (backward compatibility with pre-change cursors, FR-009). `nf` not a boolean → malformed → `ValueError`.
- **Ordering match rule**: decoded `nf` must equal the request's `newest_first` flag; mismatch → `ValueError` (FR-008). A pre-change cursor (decoded `nf=false`) is compatible with any default-ordering request.
- **Resume semantics**: include rows whose ordering-specific sort key (per R4 of research.md, the request's ordering — always equal to the cursor's after the match rule) is strictly greater than the decoded key. Position-based, no row lookup → deleted-ticket safe (FR-007), same as before.
- Malformed (undecodable base64, invalid JSON, wrong shape) → `ValueError`, unchanged (FR-010).

## State transitions

Unchanged walk semantics: page N's next-cursor → page N+1's `after` argument, until `None` cursor. The only addition is that every page in a walk uses one consistent ordering (flag stays fixed by the match rule).

## Invariants

- Within one walk (same flag, same filter): concatenated pages are strictly increasing in the ordering-specific sort key (SC-001, SC-005).
- Concatenation of all pages is a permutation of the filtered set (SC-002) — including after a mid-walk deletion.
- Any request whose cursor ordering disagrees with its flag raises `ValueError` (SC-004).
- Requests without the flag produce output identical to the previous implementation for every input (SC-003).
