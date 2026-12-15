# Phase 1 Data Model: Kind-Filtered Event Summarization

Feature branch: `001-feature` | Date: 2026-12-06

All entities from `previous-spec/data-model.md` (Event, Window, Summary) remain in force unchanged. This delta documents the one new entity and the changed processing pipeline.

## New entity

### KindSelection (`kinds` parameter)

The caller-provided, per-call restriction on which kinds are counted.

| Field | Type | Constraints |
|-------|------|-------------|
| `kinds` | collection of kind names (idiomatically a set of str) or `None` | Keyword-only; default `None`. `None` = no restriction; empty = restrict to nothing; non-empty = membership filter. |

Rules:

- Keyword-only and optional, defaulting to `None` (FR-101; research.md R-1).
- `None` or omitted → established behavior, filter step skipped entirely (FR-102; research.md R-7).
- Empty collection → empty summary `{}`; never falls back to unfiltered behavior (FR-106).
- Non-empty → an event is kind-selected iff its `kind` is a member of `kinds` (FR-103). No normalization or registry validation (spec Assumptions).
- Per-call scope only; not persisted, not validated against any kind registry.

## Unchanged entities (canonical rules still apply)

- **Event**: fixed-order 4-tuple (`event_id`: str, `user`: str, `kind`: str, `minute`: int, `bool` rejected); violating rows are malformed and silently skipped (FR-107 unchanged). See `previous-spec/data-model.md`.
- **Window**: inclusive `[start, end]`; inverted → `{}`; `start == end` single-minute. Unchanged (FR-108). See `previous-spec/data-model.md`.
- **Summary**: `{user: {kind: count}}`; zero-count users/kinds absent; empty cases → `{}`. When `kinds` restricts, only selected kinds can appear.

## Changed processing pipeline

Per-row order (only step 2 is new; steps otherwise identical to `previous-spec/data-model.md`):

```
for row in events:
    1. validate row (4 fields, types) else skip          # unchanged, FR-107
    2. if kinds is not None and non-empty and kind not in kinds: skip
       # NEW — row dropped here does NOT claim its event_id (FR-104)
    3. if event_id in seen_ids: skip                      # dedup among selected rows, FR-105
    4. seen_ids.add(event_id)
    5. if start <= minute <= end: summary[user][kind] += 1
```

Special cases:

- `kinds is None` → step 2 skipped entirely (established path byte-identical in behavior; research.md R-7).
- `kinds` empty → return `{}` (equivalent to every row failing step 2, with no IDs claimed).

## Relationships

- One KindSelection (optional) filters Events before dedup; an unselected Event cannot suppress a selected Event sharing its `event_id` (FR-104).
- One Window filters Events after kind selection; both predicates must select an Event for it to count (FR-108).
- Each counted Event contributes exactly 1 to `summary[user][kind]`; dedup remains global by `event_id` per call.
