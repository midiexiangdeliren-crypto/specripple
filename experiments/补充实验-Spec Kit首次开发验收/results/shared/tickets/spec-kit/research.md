# Phase 0 Research: Ticket Queue Cursor Pagination

## R1: Cursor representation

**Decision**: Cursor is an opaque, URL-safe base64-encoded string of the last ticket's full sort-key tuple: `(priority, created_minute, ticket_id)`, encoded as JSON.

**Rationale**: A keyset cursor based on the complete sort key (including the ID tie-break) resumes by *position* rather than by offset. This makes pagination deterministic with fully tied tickets (FR-004/FR-005), survives deletion of the referenced ticket (FR-010 — comparison against the recorded key still defines the ordering position), and cannot duplicate or skip rows when new tickets arrive between requests (edge case in spec).

**Alternatives considered**:
- Offset/limit cursor: rejected — non-deterministic when data changes or ties exist.
- Cursor = last ticket ID only: rejected — when that ticket is deleted, its priority/creation values are unknown, breaking position-based resume.
- Plaintext tuple cursor (no encoding): workable but opaque base64 signals "do not parse" to callers and handles commas/quotes in IDs safely.

## R2: Tie-break rule

**Decision**: Final sort key is `(-priority, created_minute, ticket_id)`, all ascending; ticket_id compared as a string ascending.

**Rationale**: Spec assumptions fix: higher priority first → negate priority; older first → ascending created_minute; FR-005 requires identity-based tie-break → ascending unique ticket ID yields a total order independent of input order.

**Alternatives considered**: Descending ID — allowed by spec ("direction is an implementation detail") but ascending is the conventional choice.

## R3: Default page size

**Decision**: Default `limit = 20` when the caller does not specify one (spec: "on the order of tens of tickets, e.g., 10–20").

**Rationale**: Mid-range of spec guidance; callers pass `limit` explicitly in the fixed signature, so the default applies only when `limit` is None (function contract documents this).

**Alternatives considered**: 10 — arbitrary; 20 chosen as the upper end to reduce page-request count (SC-05 friendliness).

## R4: Invalid input handling

**Decision**: Malformed/undecodable cursors raise `ValueError` (FR-009). `limit < 1` raises `ValueError`. Unrecognized status values are NOT errors — they yield an empty result (spec assumption). `status=None` means all statuses (FR-007).

**Rationale**: Spec distinguishes "invalid request → rejected" (malformed cursor) from "valid request with no matches → empty page list" (unknown status). `limit` validation is a boundary check on caller input.

**Alternatives considered**: Returning None/error codes — rejected; raising is the idiomatic Python contract and keeps the return type `(list, cursor_or_None)` clean.

## R5: Deletion-mid-walk behavior

**Decision**: Since the cursor carries the full sort key, resume uses keyset comparison (`row_key > cursor_key`), not membership lookup. A deleted ticket changes nothing: the next page starts at the next surviving row after the recorded position (FR-010).

**Rationale**: Keyset pagination never re-locates the referenced row, so deletion is inherently safe; duplicates and omissions remain impossible for surviving rows.

**Alternatives considered**: Erroring on missing ticket — explicitly forbidden by spec edge case.

## R6: Filtering and ordering interaction

**Decision**: Filter by status first, then sort the filtered rows, then paginate. The cursor key is interpreted against the same filtered ordering; requesting a page with a cursor recorded under a different status filter is not detectably invalid and simply positions within the new filtered ordering (documented in contract as undefined-but-safe).

**Rationale**: Matches spec: "only tickets with that status are included in ordering, pagination, and cursor positioning" (FR-006). One pass keeps behavior simple and matches SC-005 (no full client-side re-sort).

**Alternatives considered**: Cursor validation against filter — rejected; no reliable way to bind a cursor to a filter without extra payload, and miscombination is safe (position semantics still hold).
