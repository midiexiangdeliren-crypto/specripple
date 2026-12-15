# Phase 0 Research: Newest-First Ordering Option for Ticket Queue

## R1: How the ordering flag changes the sort key

**Decision**: One sort-key function parameterized by the flag. Default: `(-priority, created_minute, ticket_id)`. With `newest_first=True`: `(-priority, -created_minute, ticket_id)`.

**Rationale**: Negating `created_minute` flips only the within-priority direction while keeping the whole tuple comparable ascending (Python needs one direction). Priority direction and the ticket-ID tie-break are untouched, exactly as FR-002/FR-003 require. A single parameterized helper avoids duplicating the pipeline for two orderings.

**Alternatives considered**:
- Reverse the *whole* result list for the new ordering: rejected — it would also flip the ticket-ID tie-break to descending, violating FR-003.
- Two independent sort pipelines: rejected — duplicated logic, higher regression risk for the compatibility requirement (FR-004).

## R2: Representing the ordering inside the cursor

**Decision**: Add an `"nf"` boolean field to the cursor JSON payload: `{"p": priority, "c": created_minute, "t": ticket_id, "nf": bool}`. On decode, a missing `"nf"` defaults to `false`.

**Rationale**: FR-005 requires a cursor to continue paging in the ordering it was produced for, and FR-009 requires pre-change cursors (which have no ordering info) to keep working as default-ordering cursors. A missing-key default of `false` satisfies both with no migration. Old cursors decode to `nf=false`; new cursors carry their ordering explicitly.

**Alternatives considered**:
- Two cursor formats / prefixes for the two orderings: rejected — two codecs to maintain, and decode must still accept both; the flag field is simpler.
- Encoding the ordering outside the cursor payload: rejected — the cursor is the only state carried between pages; the ordering belongs with the resume position.

## R3: Mixing a cursor with the other ordering

**Decision**: If the decoded `nf` disagrees with the request's `newest_first` flag, raise `ValueError` (same error mechanism as other malformed cursors). A pre-change cursor (no `nf`) used on a default-ordering request is always compatible (`false == false`).

**Rationale**: FR-008 demands a well-defined rejection rather than arbitrary page contents. Keyset comparison under the wrong ordering could silently skip or repeat tickets, so permissive behavior is unsafe. Reuse of `ValueError` keeps the error surface unchanged (FR-010).

**Alternatives considered**:
- Silently reinterpreting the cursor under the requested ordering: rejected — position semantics break when the within-priority direction flips; tickets can be skipped or duplicated.
- Making it undefined-but-safe (like the previous feature's cross-filter cursor): rejected — unlike filters, an ordering mismatch genuinely changes the comparison direction, so behavior is not merely "different position" but potentially wrong pages; explicit rejection is cheaper to reason about.

## R4: Keyset resume under newest-first

**Decision**: Compare each row's *ordering-specific* sort key against the decoded cursor key with strict `>`, using the same comparison function for both (the one matching the request's flag — which, after R3's check, always equals the cursor's recorded ordering).

**Rationale**: Resume must be by position, not row lookup, so a deleted cursor ticket stays harmless (FR-007) — this is the same mechanism as the previous feature, just with the direction-aware key from R1. Comparing both sides in the same ordering guarantees "strictly after the last page's position" means the same thing on every page.

**Alternatives considered**: None worth recording; this is the established mechanism from `previous-spec/research.md` R5 extended with the new key.

## R5: Keyword-only parameter mechanics

**Decision**: Signature becomes `def list_tickets(tickets, limit, after=None, status=None, *, newest_first=False):`.

**Rationale**: `*` makes `newest_first` keyword-only per the requirement, while every existing positional/keyword call site (`(rows, 2)`, `(rows, 2, after=cur, status="open")`) remains valid unchanged (FR-004/FR-010). Default `False` means omitting the flag is byte-identical to today's behavior.

**Alternatives considered**: `newest_first=None` sentinel meaning "unset": rejected — the requirement specifies a boolean flag; a plain `False` default is simpler and unambiguous.
