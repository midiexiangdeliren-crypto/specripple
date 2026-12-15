# Feature Specification: Newest-First Ordering Option for Ticket Queue

**Feature Branch**: `001-feature`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description (BRIEF.md): "Add an optional keyword-only newest_first flag to list_tickets. True sorts tickets of the same priority by newest creation minute first; priority remains descending and a tie still uses the ticket ID in ascending order. A cursor produced for this ordering should continue paging in that ordering, including on status-filtered pages and when the last ticket has since been removed. Default ordering and existing cursor behavior must remain compatible."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Request newest-first ordering within a priority (Priority: P1)

An agent who wants to see the most recently created work at each urgency level requests the queue with newest-first ordering. Higher-priority tickets still come first; within the same priority, tickets created in a later minute come before tickets created in an earlier minute. When two tickets share both priority and creation minute, the tie is still settled by ticket identity in ascending order, exactly as in the default ordering.

**Why this priority**: This is the core of the change — without the new ordering behavior the flag delivers nothing.

**Independent Test**: Can be fully tested by preparing tickets with mixed priorities and creation minutes, requesting the queue with the flag enabled, and verifying the resulting order; then repeating with ties on priority and creation minute to confirm identity-based tie-breaking.

**Acceptance Scenarios**:

1. **Given** tickets with distinct priorities and creation minutes, **When** the queue is requested with newest-first enabled, **Then** ordering is higher priority first, and within a priority, later creation minute first.
2. **Given** tickets of the same priority where some were created later, **When** the queue is requested with newest-first enabled, **Then** within that priority the newest tickets appear before older ones (the reverse of the default within-priority order).
3. **Given** tickets tied on both priority and creation minute, **When** the queue is requested with newest-first enabled, **Then** those ties are ordered by ticket identity ascending — the same tie-break as the default ordering.

---

### User Story 2 - Pagination continues in the requested ordering (Priority: P2)

An agent paging through a newest-first queue moves from page to page and every page continues in the same newest-first ordering. This holds when pages are filtered by status, and it holds even if the ticket that ended a page has since been removed: the next page resumes from the recorded position without duplicates or omissions.

**Why this priority**: A flag whose cursors do not continue correctly across pages is unusable in practice, but it is only exercised once the ordering itself exists.

**Independent Test**: Can be fully tested by walking all pages of a newest-first queue (plain and status-filtered), verifying concatenated page contents follow the ordering exactly once each; then removing the cursor's referenced ticket mid-walk and verifying safe resume.

**Acceptance Scenarios**:

1. **Given** a newest-first page ending with a cursor, **When** the next page is requested with the same flag and cursor, **Then** pagination continues in newest-first order with no tickets skipped, repeated, or reordered.
2. **Given** a newest-first, status-filtered page ending with a cursor, **When** the next page is requested with the same flag, filter, and cursor, **Then** pagination continues deterministically within the filtered set in newest-first order.
3. **Given** the last ticket of a newest-first page has been deleted, **When** the next page is requested with the same flag and cursor, **Then** the next page resumes from the cursor's position in the newest-first ordering with no duplicates or omissions among surviving tickets.

---

### User Story 3 - Default behavior unchanged (Priority: P2)

A caller who does not use the new flag sees exactly the behavior they see today: the default ordering (priority descending, older first within priority, identity ascending on ties) and every cursor already issued for the default ordering continues to work unchanged, including on status-filtered pages and after the referenced ticket is deleted.

**Why this priority**: Compatibility is a hard requirement of the change; existing consumers must not be affected. It is ranked with US2 because both are correctness guarantees on top of the core ordering.

**Independent Test**: Can be fully tested by exercising the queue without the flag and with pre-existing default-ordering cursors (plain, status-filtered, and deleted-ticket resume cases) and verifying results are identical to the documented previous behavior.

**Acceptance Scenarios**:

1. **Given** any request that omits the new flag, **When** the queue is returned, **Then** ordering, ties, and pagination match the default (previous) behavior exactly.
2. **Given** a cursor produced earlier under the default ordering, **When** it is used on a request that omits the new flag (with or without a status filter), **Then** pagination continues exactly as it did before this change.
3. **Given** a default-ordering cursor whose referenced ticket has been deleted, **When** the next page is requested without the flag, **Then** resume remains position-based and safe, as before.

---

### Edge Cases

- What happens when the caller explicitly passes the flag as false? Identical to omitting it (default ordering).
- What happens when a cursor produced with the new ordering is supplied to a request without the flag (or vice versa)? The result must be well-defined — a rejected request with a clear error rather than arbitrary page contents.
- What happens when a newest-first page boundary falls between tickets fully tied on priority and creation minute? The identity tie-break keeps boundaries stable and deterministic.
- What happens when a status-filtered newest-first page's last ticket is deleted? Resume is by recorded position in the filtered newest-first ordering — no duplicates or omissions.
- What happens when the flag is combined with an empty dataset or a status matching no tickets? An empty page list with no next cursor, as today.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The queue listing MUST accept an optional, keyword-only ordering flag whose default value is false.
- **FR-002**: When the flag is true, the queue MUST order tickets by priority descending, then by creation minute descending (newest first) within a priority.
- **FR-003**: When the flag is true and priority and creation minute are both tied, the system MUST still break the tie by ticket identity in ascending order (the same final tie-break as the default ordering).
- **FR-004**: When the flag is false or omitted, the ordering and tie-breaking MUST be identical to the previously documented default behavior.
- **FR-005**: A cursor produced under an ordering MUST record which ordering it was produced for; when used to resume, pagination MUST continue in that same ordering.
- **FR-006**: A cursor MUST continue to work on status-filtered pages under the same ordering: filtering applies before ordering and pagination, and cursor positioning is within the filtered set.
- **FR-007**: Resume MUST remain position-based: when the ticket referenced by a cursor has been removed, the next page MUST resume from the cursor's position in the applicable ordering without duplicates or omissions among surviving tickets.
- **FR-008**: Supplying a cursor produced under a different ordering than the request asks for MUST be rejected with a clear error rather than producing arbitrary page contents.
- **FR-009**: Existing cursors issued before this change (which do not record an ordering) MUST continue to be accepted for default-ordering requests with unchanged behavior.
- **FR-010**: All previously documented error and edge behavior (invalid cursors, invalid page size, unmatched status filters, empty results) MUST remain unchanged when the flag is not used, and MUST apply identically when the flag is used.

### Key Entities *(include if feature involves data)*

- **Ticket**: unchanged from the existing queue feature — unique stable identifier, ordered priority, minute-granularity creation time, status.
- **Page**: unchanged — a contiguous slice of the ordered (optionally status-filtered) queue with a next-page cursor absent on the final page.
- **Cursor**: now additionally records the ordering it was produced for, so resume continues in that ordering. Cursors created before this change carry no ordering information and are interpreted as default ordering.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of page walks with the flag enabled return tickets in the required order (priority descending, creation minute descending within priority, identity ascending on full ties), verified by comparing every consecutive pair across all pages.
- **SC-002**: Walking all pages with the flag enabled returns each ticket exactly once — zero duplicates and zero omissions — including on status-filtered walks and when the cursor's referenced ticket is deleted mid-walk.
- **SC-003**: 100% of pre-change default-ordering cursors continue to paginate with unchanged behavior on requests that omit the flag.
- **SC-004**: Every request that mixes a cursor with the other ordering is rejected with a clear error in 100% of cases, never returning arbitrary page contents.
- **SC-005**: Repeated identical newest-first page walks over the same data produce identical page sequences in 100% of runs.

## Assumptions

- The change extends the existing ticket queue feature (see `previous-spec/`); all its assumptions, ordering rules, cursor semantics, and error behavior carry over unchanged except where this spec modifies them.
- Creation time remains minute-granularity, so ties on (priority, creation minute) remain realistic and the identity tie-break stays necessary.
- The flag affects only within-priority direction of creation time; priority direction and the identity tie-break never change.
- "Keyword-only" means the flag cannot be supplied positionally; existing positional call sites remain valid.
- Cursor compatibility means cursors without ordering information are treated as default ordering; no migration of previously issued cursors is needed.
- A rejected mismatched-ordering cursor uses the same clear-error mechanism as other invalid cursors.
