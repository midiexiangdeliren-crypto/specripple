# Contract: `app.summarize`

Public API contract of the existing entry point `app.py` (function `summarize`). This is the only external interface of the feature.

## Signature

```python
summarize(events, start, end) -> dict
```

## Parameters

| Name | Type | Meaning |
|------|------|---------|
| `events` | iterable of 4-tuples `(event_id, user, kind, minute)` | Raw activity events, possibly out of order, with duplicates and malformed rows. |
| `start` | int | Window lower bound in whole minutes, **inclusive**. |
| `end` | int | Window upper bound in whole minutes, **inclusive**. |

## Return value

`{user: {kind: count}}` — `dict[str, dict[str, int]]`.

- Only events with `start <= minute <= end` and a first-time-seen, well-formed `event_id` are counted.
- Users with no counted events do not appear; kinds with zero counts do not appear.
- Empty input / all malformed / none in window / inverted window → `{}`.

## Behavior contract (mapped to requirements)

1. **Windowing (FR-001)**: inclusive at both bounds; plain integer comparison; no timezone/calendar interpretation. Inverted window (`start > end`) → `{}`; `start == end` counts only that exact minute.
2. **Aggregation (FR-002)**: counts grouped by `user`, then by `kind`.
3. **Dedup (FR-003, FR-004)**: global by `event_id` for the duration of the call; the first **well-formed** occurrence of an ID is counted; later occurrences are skipped even if content differs. Malformed rows never claim their ID. Dedup is per call, not persisted.
4. **Order independence (FR-005)**: identical input content in any order yields identical result dicts.
5. **Malformed tolerance (FR-006, FR-007)**: a row is malformed and silently skipped (no exception, no error channel) if:
   - it is not a sequence of exactly 4 elements; or
   - `event_id`, `user`, or `kind` is missing/not a `str`; or
   - `minute` is missing, or not an `int` (`bool` rejected).
   All remaining well-formed rows are still processed.
6. **Empty result (FR-008, FR-009)**: no users/kinds with zero counts are ever present; empty cases return `{}`.

## Error behavior

The function MUST NOT raise for any input covered by the rules above (malformed rows, empty iterables, inverted windows). Behavior for a non-iterable `events` argument is unspecified (outside the contract; a caller error).

## JSON representation (for test comparison / serialization)

For byte-identical comparison (SC-002), serialize with users and kinds sorted:

```python
import json
json.dumps(summary, sort_keys=True)
```

## Examples

```python
summarize([], 0, 10)                       # -> {}
summarize([("e1", "alice", "login", 5)], 0, 10)
# -> {"alice": {"login": 1}}
summarize([("e1", "alice", "login", 5),
           ("e1", "alice", "login", 5),    # duplicate ID -> ignored
           ("e2", "alice", "logout", 7),
           ("e3", "bob", "login", 20)],    # out of window -> ignored
          0, 10)
# -> {"alice": {"login": 1, "logout": 1}}
summarize([("e4", "alice", "login", 15)], 0, 10)
# -> {}                                    # outside window
summarize([("bad", "alice", "login")], 0, 10)   # wrong arity -> skipped
# -> {}
summarize([("e5", "carol", "login", 3)], 10, 0)
# -> {}                                    # inverted window
```
