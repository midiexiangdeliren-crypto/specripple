# Feature Specification: Kind-Filtered Event Summarization

**Feature Branch**: `001-feature`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description (BRIEF.md): "Add an optional keyword-only kinds argument to summarize so a customer can request only certain event kinds. None preserves the current behavior; an empty set returns no counts. When kinds is provided, filter out events of unselected kinds before deduplication so they cannot suppress a selected event with the same ID. Do not change the established window bounds or other behavior when kinds is omitted."

**Context**: This is a requirement change on top of the existing Activity Event Window Summarization feature (see `previous-spec/`). All existing behavior — inclusive window bounds, per-user per-kind counts, global first-well-formed-occurrence dedup, order independence, silent malformed-entry tolerance — remains in force and unchanged unless stated below.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Request a summary restricted to selected kinds (Priority: P1)

A consumer of activity data submits a batch of events with a time window and, additionally, a set of event kinds they care about. The summary counts only events whose kind is one of the selected kinds; events of unselected kinds are excluded entirely and do not appear in any per-user count.

**Why this priority**: This is the change's core value — customers currently receive counts for every kind and cannot scope a summary to the kinds they need.

**Independent Test**: Submit a batch containing multiple kinds with `kinds` set to a subset, and verify the result contains only selected kinds' counts, identical to manually filtering the batch first.

**Acceptance Scenarios**:

1. **Given** a batch with events of kinds "login" and "logout" inside the window, **When** a summary is requested with `kinds={"login"}`, **Then** only "login" counts appear and no "logout" count exists for any user.
2. **Given** a batch with several users, **When** a summary is requested with `kinds` selecting multiple kinds, **Then** each user's entry reports counts only for the selected kinds that user generated.
3. **Given** a batch where no event's kind is selected, **When** a summary is requested with a non-empty `kinds`, **Then** the result is an empty summary.

---

### User Story 2 - Omitting kinds preserves current behavior (Priority: P1)

A consumer who does not pass the new argument gets exactly the same summary as before the change. When `kinds` is omitted (or passed as `None`), no behavior changes: window bounds, dedup, malformed tolerance, and result shape are all identical to the established contract.

**Why this priority**: Backward compatibility is a hard requirement of the change; existing callers must be unaffected.

**Independent Test**: For any batch, calling with and without an explicit `kinds=None` yields identical results to the documented pre-change behavior for that batch.

**Acceptance Scenarios**:

1. **Given** any batch and window, **When** a summary is requested without the `kinds` argument, **Then** the result equals the established pre-change summary for that batch.
2. **Given** any batch and window, **When** a summary is requested with `kinds=None` passed explicitly, **Then** the result is identical to omitting the argument.
3. **Given** a batch with duplicate IDs where one occurrence's kind is any kind at all, **When** a summary is requested without `kinds`, **Then** dedup behaves exactly as before (first well-formed occurrence wins, global by ID).

---

### User Story 3 - Kind filtering happens before deduplication (Priority: P2)

When `kinds` is provided, events of unselected kinds are removed from consideration before duplicate detection. An unselected-kind occurrence of an event ID must never suppress a selected-kind occurrence of the same ID.

**Why this priority**: This defines the interaction between the new filter and existing dedup semantics; getting it wrong would silently drop counts customers explicitly asked for. It is a correctness subtlety rather than a standalone capability, hence P2.

**Independent Test**: Submit a batch where the same event ID appears twice — first with an unselected kind, then with a selected kind (same or different window position) — and verify the selected occurrence is counted.

**Acceptance Scenarios**:

1. **Given** `kinds={"login"}` and event ID "e1" appearing first as `("e1", "alice", "logout", 5)` then as `("e1", "alice", "login", 5)`, **When** a summary is requested, **Then** the "login" occurrence is counted once.
2. **Given** `kinds` selecting kind K, and event ID "e2" appearing multiple times all with kind K, **When** a summary is requested, **Then** the first well-formed occurrence with kind K is counted and later ones are ignored (dedup still applies within the selected kinds).
3. **Given** `kinds={"login"}` and the only occurrence of event ID "e3" has kind "logout", **When** a summary is requested, **Then** "e3" is not counted and — because it was filtered before dedup — a later selected-kind occurrence of "e3" would still be countable.

---

### User Story 4 - Empty kind selection yields an empty summary (Priority: P2)

A consumer passing an explicitly empty set of kinds receives an empty summary rather than the unfiltered behavior: selecting nothing means counting nothing.

**Why this priority**: The brief defines this as a distinct, deliberate semantic (empty set ≠ None); it must be unambiguous but is a small corner of the change.

**Independent Test**: Call with `kinds=set()` (or any empty collection) over a batch that would otherwise produce counts, and verify the result is empty.

**Acceptance Scenarios**:

1. **Given** a batch with well-formed in-window events, **When** a summary is requested with `kinds=set()`, **Then** the result is an empty summary with no users or counts.
2. **Given** a batch with well-formed in-window events, **When** a summary is requested with `kinds=set()`, **Then** no error is raised and the call behaves identically to any other "nothing selected" case.

### Edge Cases

- What happens when `kinds` contains kind names that match no event in the batch? The result contains no counts for those kinds (they simply never appear); this is not an error.
- What happens when the same event ID appears once as a selected kind and once as an unselected kind, in the opposite order (selected first)? The selected occurrence is counted; the unselected occurrence is filtered before dedup and has no effect either way.
- What happens when a malformed row's would-be kind happens to equal a selected kind? Malformed-row handling is unchanged: the row is skipped before any kind filtering or dedup, exactly as before.
- What happens when `kinds` is provided along with an inverted or single-minute window? Window semantics are unchanged; filtering and windowing compose (both must select an event for it to count).
- What happens when `kinds` is a collection other than a set (e.g., list or tuple)? Membership is what matters; any collection supporting membership testing for kind names is acceptable input (documented as an assumption, not a new requirement).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-101**: `summarize` MUST accept an additional optional keyword-only parameter `kinds`, defaulting to `None`, in addition to the established positional parameters (`events`, `start`, `end`).
- **FR-102**: When `kinds` is `None` or omitted, the system MUST behave in all respects exactly as the established pre-change behavior (window bounds, dedup, malformed tolerance, aggregation, result shape unchanged).
- **FR-103**: When `kinds` is provided and non-empty, the system MUST count only events whose kind is a member of `kinds`; events of unselected kinds MUST NOT appear in any count.
- **FR-104**: When `kinds` is provided and non-empty, the system MUST exclude events of unselected kinds BEFORE duplicate detection, so an unselected-kind occurrence of an event ID cannot suppress a selected-kind occurrence of the same ID.
- **FR-105**: When `kinds` is provided and non-empty, de-duplication MUST still apply among the selected events: the first well-formed selected occurrence of an ID is counted, later occurrences of that ID are ignored.
- **FR-106**: When `kinds` is provided as an empty collection, the system MUST return an empty summary and MUST NOT fall back to unfiltered behavior.
- **FR-107**: Malformed-row handling MUST be unchanged when `kinds` is provided: malformed rows are silently skipped before kind filtering and dedup, exactly as in the established behavior.
- **FR-108**: Window semantics MUST be unchanged in all cases: inclusive bounds `[start, end]`, inverted window yields an empty summary, and an event must satisfy both the window and (when provided) the kind selection to be counted.

### Key Entities *(include if feature involves data)*

- **Event**: Unchanged from the established feature — identifier, user, kind, minute; fixed-order 4-tuple.
- **KindSelection**: The new optional, caller-provided collection of kind names (`kinds`). `None` means "no restriction"; empty means "restrict to nothing". It does not persist or validate against any registry of valid kinds.
- **Window**: Unchanged — inclusive minute range `[start, end]`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-101**: For any batch and window, a summary requested without `kinds` (or with `kinds=None`) is identical to the established pre-change summary in 100% of test cases.
- **SC-102**: For any batch, window, and non-empty `kinds` selection, the summary equals a manually computed count over the batch pre-filtered to selected kinds (before dedup) in 100% of test cases.
- **SC-103**: In every test case where an event ID has both a selected-kind occurrence and an unselected-kind occurrence, the selected occurrence is counted (never suppressed by the unselected occurrence) — 100% of such cases.
- **SC-104**: Passing `kinds=set()` yields an empty summary in 100% of test cases, with no error raised.
- **SC-105**: Adding the `kinds` argument introduces no perceptible delay for batches on the order of thousands of events.

## Assumptions

- `kinds` members are compared against event kinds by plain membership test; no normalization (case folding, trimming) is applied.
- Any collection supporting membership testing (set, list, tuple, frozenset) is acceptable for `kinds`; sets are the documented idiomatic usage.
- `kinds` is positional-or-keyword-free: it is keyword-only, so existing positional calls cannot accidentally bind to it.
- Kind names in `kinds` are strings, matching the established type of the `kind` field; behavior for non-string members is unspecified (membership simply never matches string kinds).
- All established assumptions from the previous spec (`previous-spec/spec.md`) remain in force for unchanged behavior.
