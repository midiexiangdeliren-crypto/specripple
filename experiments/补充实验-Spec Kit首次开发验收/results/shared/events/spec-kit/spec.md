# Feature Specification: Activity Event Window Summarization

**Feature Branch**: `001-feature`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "Summarize incoming activity events for a bounded time window. Events may arrive out of order and with duplicate IDs. Return how many events of each kind occurred per user. Ignore malformed entries so that a single bad event does not prevent processing the others."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Count events per user and kind within a window (Priority: P1)

A consumer of activity data submits a batch of raw activity events together with a time window (a start and an end bound, expressed in whole minutes). The system returns a summary that, for each user, states how many events of each kind that user generated inside the window. Events whose timestamp falls outside the window contribute to nothing.

**Why this priority**: This is the core deliverable — without a correct per-user, per-kind count for a window, the feature has no value.

**Independent Test**: Can be fully tested by submitting a small set of well-formed events spanning inside and outside the window and verifying the returned counts per user and kind.

**Acceptance Scenarios**:

1. **Given** a set of well-formed events with timestamps inside and outside the window, **When** a summary is requested for that window, **Then** only events whose timestamp falls within the window (inclusive of both bounds) are counted.
2. **Given** events from multiple users and kinds inside the window, **When** a summary is requested, **Then** the result reports, for each user, a separate count for each kind observed for that user.
3. **Given** a user with no events in the window, **When** a summary is requested, **Then** that user does not appear in the result.
4. **Given** no events at all (empty input), **When** a summary is requested, **Then** the result is an empty summary with no users or kinds reported.

---

### User Story 2 - Tolerate out-of-order arrival (Priority: P2)

Events arrive in arbitrary order; a later event may carry an earlier timestamp. The ordering in which events were received must not affect the summary: what matters is each event's own timestamp relative to the window.

**Why this priority**: Out-of-order arrival is an explicit, expected property of the incoming data; without tolerance, results would depend on arrival luck rather than content.

**Independent Test**: Can be tested by submitting the same set of events twice — once in chronological order and once shuffled — and verifying both runs produce identical summaries.

**Acceptance Scenarios**:

1. **Given** the same events delivered in two different arrival orders, **When** a summary is requested, **Then** both runs return identical per-user, per-kind counts.
2. **Given** an event whose timestamp is inside the window but which arrives after events with later timestamps, **When** a summary is requested, **Then** the event is counted normally.

---

### User Story 3 - De-duplicate events by ID (Priority: P2)

Each event carries a unique event identifier. When the same event ID appears more than once (e.g., a redelivery), only one occurrence is counted. Duplicates are recognized globally by event ID, not per user or per kind.

**Why this priority**: Duplicate delivery is explicitly expected; counting redeliveries would silently inflate every summary.

**Independent Test**: Can be tested by submitting a batch containing repeated event IDs and verifying each ID contributes exactly once to the counts.

**Acceptance Scenarios**:

1. **Given** an event ID that appears multiple times with identical content, **When** a summary is requested, **Then** the event is counted exactly once.
2. **Given** two different event IDs with otherwise identical content (same user, kind, timestamp), **When** a summary is requested, **Then** both are counted as distinct events.
3. **Given** a duplicate ID where only the first occurrence is well-formed enough to count, **When** a summary is requested, **Then** the ID contributes at most once, and the malformed repetition is ignored (see User Story 4).

---

### User Story 4 - Ignore malformed entries without aborting (Priority: P1)

Individual entries in the batch may be malformed — for example, missing fields, fields of the wrong kind, or a timestamp that is not a whole minute. A malformed entry must be skipped, and all remaining well-formed entries must still be processed. One bad event must never prevent the others from being summarized.

**Why this priority**: Robustness against bad data is what makes the summary trustworthy in practice; without it a single corrupt record would make the whole feature unusable.

**Independent Test**: Can be tested by submitting a batch that mixes well-formed events with a variety of malformed ones and verifying the summary matches the counts of the well-formed events alone.

**Acceptance Scenarios**:

1. **Given** a batch containing well-formed events and one malformed entry, **When** a summary is requested, **Then** all well-formed events are counted and the malformed entry is skipped.
2. **Given** a batch where every entry is malformed, **When** a summary is requested, **Then** the result is an empty summary and no error is surfaced.
3. **Given** an entry missing any required field (identifier, user, kind, or timestamp), **When** a summary is requested, **Then** that entry is ignored.
4. **Given** an entry whose timestamp is not a whole-minute value or whose fields are of the wrong type, **When** a summary is requested, **Then** that entry is ignored.

### Edge Cases

- What happens when the window bounds are inverted (start after end)? The result is an empty summary; no event can fall inside an empty window.
- What happens when start equals end? A single-minute window: only events stamped exactly at that minute count.
- What happens when the same event ID appears with different content (e.g., different user or timestamp)? The first well-formed occurrence wins; subsequent occurrences of that ID are ignored regardless of content.
- What happens with a very large number of duplicate IDs? De-duplication applies uniformly; a repeated ID still counts once no matter how many times it appears.
- What happens when event fields have extra or unknown data attached? Extra data does not disqualify an event; only the required fields matter for counting.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST accept a bounded time window defined by a start bound and an end bound, expressed in whole minutes, and summarize events whose timestamp lies within the window, inclusive of both bounds.
- **FR-002**: The system MUST produce a summary organized by user, and within each user, a count for each event kind observed for that user inside the window.
- **FR-003**: The system MUST count each event at most once, recognizing events by their event identifier; repeated occurrences of the same identifier MUST NOT increase any count.
- **FR-004**: De-duplication MUST be global by event identifier (not scoped per user, kind, or window), and the first well-formed occurrence of an identifier MUST be the one counted.
- **FR-005**: The system MUST NOT depend on the arrival order of events: identical input content delivered in any order MUST yield an identical summary.
- **FR-006**: The system MUST skip malformed entries — those missing any required field (identifier, user, kind, timestamp), having fields of the wrong type, or carrying a non-whole-minute timestamp — and MUST still summarize all remaining well-formed entries.
- **FR-007**: The system MUST treat a malformed entry as silently ignored: it MUST NOT surface an error, abort, or affect any count.
- **FR-008**: The system MUST return an empty summary (no users, no kinds, no counts) when there are no events, all events are malformed, or no event falls inside the window.
- **FR-009**: The system MUST report users with zero events inside the window as absent from the summary rather than as empty entries.

### Key Entities *(include if feature involves data)*

- **Event**: A single recorded activity occurrence. Attributes: a unique event identifier; the user who performed the activity; the kind of activity; the minute at which it occurred. Identity is defined by the event identifier.
- **User**: The actor associated with events. Appears in the summary only if the user has at least one counted event in the window.
- **Kind**: The category of activity. Counts are aggregated per kind within each user.
- **Window**: The bounded minute range (start, end) used to filter events; inclusive at both ends.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Given any batch of events, the summary matches a manually computed per-user, per-kind count of well-formed, de-duplicated events inside the window in 100% of test cases.
- **SC-002**: Delivering the same events in two different arrival orders produces byte-identical summaries in 100% of test cases.
- **SC-003**: Introducing a malformed entry into an otherwise valid batch changes no count relative to the batch without that entry (the malformed entry is fully ignored) in 100% of test cases.
- **SC-004**: Re-adding an already-present event ID (any number of times) changes no count in the summary.
- **SC-005**: A summarization over a typical batch completes fast enough that a user does not perceive a delay for batches on the order of thousands of events.

## Assumptions

- The time window bounds (`start`, `end`) are whole-minute integers, and the window is inclusive of both bounds; this matches the documented interface contract of the existing entry point.
- An event row carries exactly four required fields in a fixed order: event identifier, user, kind, and minute; any deviation in arity or type makes the row malformed.
- "Duplicate IDs" means the same event identifier appearing more than once; the first well-formed occurrence is authoritative and later ones are ignored even if their content differs.
- Malformed entries are ignored silently (no error reporting mechanism is required in this version).
- Event kinds and users are taken as given from the data; there is no registry of valid users or kinds, and unknown values are counted as-is.
- Timestamps are compared as plain integer minutes; no timezone or calendar interpretation is applied.
- Empty or all-malformed input yields an empty summary rather than an error.
