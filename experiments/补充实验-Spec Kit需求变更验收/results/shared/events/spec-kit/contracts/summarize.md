# Contract: `app.summarize`

Public API contract of the entry point `app.py` (function `summarize`), updated for the kind-filtering change. This is the only external interface of the feature. The previous contract is `previous-spec/contracts/summarize.md`; everything not restated here is unchanged.

## Signature

```python
summarize(events, start, end, *, kinds=None) -> dict
```

## Parameters

| Name | Type | Meaning |
|------|------|---------|
| `events` | iterable of 4-tuples `(event_id, user, kind, minute)` | Raw activity events, possibly out of order, with duplicates and malformed rows. Unchanged. |
| `start` | int | Window lower bound in whole minutes, **inclusive**. Unchanged. |
| `end` | int | Window upper bound in whole minutes, **inclusive**. Unchanged. |
| `kinds` | collection of kind names (set/list/tuple/frozenset of str) or `None`, keyword-only, default `None` | Optional restriction: count only events whose `kind` is a member. `None` = no restriction. Empty collection = count nothing. |

## Return value

`{user: {kind: count}}` — `dict[str, dict[str, int]]`. Unchanged shape.

- Only events with `start <= minute <= end`, a first-time-seen well-formed `event_id` **among kind-selected rows**, and (when `kinds` is non-empty) a `kind` that is a member of `kinds` are counted.
- Users with no counted events do not appear; kinds with zero counts (including selected kinds matching no events) do not appear.
- Empty input / all malformed / none in window / none kind-selected / empty `kinds` / inverted window → `{}`.

## Behavior contract (mapped to requirements)

1. **Windowing (FR-108, unchanged)**: inclusive at both bounds; plain integer comparison; inverted window → `{}`; `start == end` counts only that exact minute.
2. **Aggregation (unchanged)**: counts grouped by `user`, then by `kind`.
3. **Kind selection (FR-103, FR-106)**: when `kinds` is `None` or omitted, no filtering (behavior identical to the previous contract). When `kinds` is non-empty, an event counts only if `kind in kinds`. When `kinds` is empty, the result is `{}` — never the unfiltered behavior.
4. **Filter-before-dedup (FR-104)**: kind filtering is applied BEFORE duplicate detection. An event dropped by the kind filter does NOT register its `event_id`; therefore an unselected-kind occurrence of an ID cannot suppress a later selected-kind occurrence of the same ID.
5. **Dedup among selected (FR-105, FR-003/FR-004 unchanged otherwise)**: global by `event_id` for the duration of the call; the first well-formed **kind-selected** occurrence of an ID is counted; later occurrences of that ID are skipped even if content differs. Malformed rows never claim their ID. Dedup is per call, not persisted.
6. **Order independence (unchanged, FR-005)**: identical input content (and identical `kinds`) in any order yields identical result dicts.
7. **Malformed tolerance (FR-107, unchanged)**: a row is malformed and silently skipped (no exception, no error channel) under the exact same rules as before — not a sequence of exactly 4 elements; `event_id`/`user`/`kind` missing or not `str`; `minute` missing, not `int`, or `bool`. Malformed-row handling is unaffected by `kinds`; validation precedes kind filtering.
8. **Empty result (unchanged, FR-008/FR-009)**: no users/kinds with zero counts ever present; empty cases return `{}`.

## Processing order per row (normative)

1. Well-formedness validation (unchanged rules) → skip if malformed.
2. If `kinds` is non-empty and `kind not in kinds` → skip **without claiming the event_id**.
3. If `event_id` already seen → skip.
4. Record `event_id` as seen.
5. If `start <= minute <= end` → increment `summary[user][kind]`.

Special case: `kinds is None` → step 2 skipped entirely. `kinds` empty → return `{}`.

## Error behavior

Unchanged: the function MUST NOT raise for any input covered by the rules above (malformed rows, empty iterables, inverted windows, empty `kinds`). Behavior for a non-iterable `events` argument is unspecified (caller error).

## JSON representation (for test comparison / serialization)

Unchanged: `json.dumps(summary, sort_keys=True)` for byte-identical comparison.

## Examples

```python
summarize([("e1", "alice", "login", 5)], 0, 10)                       # unchanged
# -> {"alice": {"login": 1}}

summarize([("e1", "alice", "login", 5), ("e2", "alice", "logout", 7)],
          0, 10, kinds={"login"})
# -> {"alice": {"login": 1}}            # logout filtered by kinds

summarize([("e1", "alice", "logout", 5), ("e1", "alice", "login", 5)],
          0, 10, kinds={"login"})
# -> {"alice": {"login": 1}}            # filter-before-dedup: unselected logout occurrence
                                        # does not suppress the selected login occurrence

summarize([("e1", "alice", "login", 5), ("e1", "alice", "login", 6)],
          0, 10, kinds={"login"})
# -> {"alice": {"login": 1}}            # dedup still applies among selected rows

summarize([("e1", "alice", "login", 5)], 0, 10, kinds=set())
# -> {}                                 # empty kinds -> empty summary

summarize([("e1", "alice", "login", 5), ("e1", "alice", "logout", 7)],
          0, 10, kinds=None)
# -> {"alice": {"login": 1, "logout": 1}}   # identical to omitting kinds
```
