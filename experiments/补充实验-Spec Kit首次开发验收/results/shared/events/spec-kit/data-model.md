# Phase 1 Data Model: Activity Event Window Summarization

Feature branch: `001-feature` | Date: 2026-12-06

## Entities

### Event

A single recorded activity occurrence. Input shape: a fixed-order 4-tuple (sequence of length 4).

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `event_id` | string | yes | Global identity; duplicates by this value are collapsed. First well-formed occurrence wins. |
| `user` | string | yes | Actor; groups the summary at the top level. |
| `kind` | string | yes | Activity category; groups counts within a user. |
| `minute` | integer (not bool) | yes | Plain minute value compared against the window; no timezone/calendar meaning. |

Validation rules (a violating row is *malformed* and silently skipped, FR-006/FR-007):

- Row has exactly 4 elements (wrong arity → malformed).
- Each field present and of the type above (`bool` is not accepted as `minute`).
- Extra/unknown attached data does not disqualify an event (per spec Edge Case) — under the fixed 4-tuple contract there is no extra payload slot; arity beyond 4 is malformed.
- Values are taken as given: no registry of valid users or kinds (Assumption 6).

No state transitions — events are immutable input records.

### Window

The bounded minute range used to filter events.

| Field | Type | Constraints |
|-------|------|-------------|
| `start` | integer | Inclusive lower bound, in minutes. |
| `end` | integer | Inclusive upper bound, in minutes. |

Rules:

- An event is in-window iff `start <= minute <= end` (inclusive of both bounds, FR-001).
- `start > end` (inverted): empty window → empty summary.
- `start == end`: single-minute window; only events stamped exactly at that minute count.

### Summary (output)

`{user: {kind: count}}` — a mapping from user name to a mapping from kind name to the number of counted in-window events.

Rules:

- Users with zero in-window events are absent (FR-009); kinds with zero counts likewise never appear.
- No events / all malformed / none in window / inverted window → `{}` (FR-008).
- Result is content-determined: any arrival order of identical input yields identical counts (FR-005).

## Relationships

- One Window filters many Events (0..n selected).
- Many Events aggregate into one Summary; each counted Event contributes exactly 1 to `summary[user][kind]`.
- Event identity (`event_id`) is unique per counted event within a batch call; dedup scope is the whole call (global), not persisted across calls.

## Derived aggregation (pseudocode-level, no implementation)

```
seen_ids = set()
summary = {}
for row in events:
    validate row (4 fields, types) else skip
    if event_id in seen_ids: skip
    seen_ids.add(event_id)
    if start <= minute <= end:
        summary[user][kind] += 1
return summary
```
