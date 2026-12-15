# Phase 0 Research: Activity Event Window Summarization

Feature branch: `001-feature` | Date: 2026-12-06

All NEEDS CLARIFICATION items from Technical Context are resolved below. There were no external unknowns: the problem is fully specified by `spec.md` and the documented interface of the existing entry point `app.py`.

## R-1: Language and runtime

- **Decision**: Pure Python 3, standard library only.
- **Rationale**: The existing entry point `app.py` is a plain Python module with no dependencies, build system, or packaging. The feature is a single pure function; any framework or dependency would be unjustified complexity.
- **Alternatives considered**: None relevant — the interface contract is fixed by the existing module.

## R-2: Window semantics (inclusive bounds, integer minutes)

- **Decision**: Window `[start, end]` is inclusive at both ends; compare event `minute` as a plain integer: `start <= minute <= end`.
- **Rationale**: FR-001 and the Assumptions section state whole-minute integers with inclusive bounds; no timezone or calendar interpretation. Inverted bounds (`start > end`) match no event, yielding an empty summary (spec Edge Case). `start == end` counts only events stamped at exactly that minute.
- **Alternatives considered**: Half-open `[start, end)` — rejected; spec explicitly requires inclusive of both bounds.

## R-3: Malformed-entry detection rules

- **Decision**: A row is malformed (and silently skipped) if any of the following holds:
  1. It is not a sequence/tuple of exactly 4 elements (wrong arity).
  2. `event_id` is not a string (or is absent/None). The spec fixes the required fields as identifier, user, kind, minute; identity is the event identifier, so it must be present and hashable-by-value.
  3. `user` or `kind` is not a string (or is absent/None).
  4. `minute` is not an integer (`int`, excluding `bool`, which is a subclass of `int` and must be rejected as a wrong-type value), or is absent/None.
  5. Extra/unknown attached data does NOT disqualify a row (spec Edge Case) — but the documented row shape is a fixed-order 4-tuple, so under the tuple contract arity > 4 is malformed; if richer mappings are ever supported, extra keys would be ignored.
- **Rationale**: FR-006/FR-007 and Assumption 2 ("four required fields in a fixed order; any deviation in arity or type makes the row malformed"). Silent skipping means no exception, no logging requirement, no error channel.
- **Alternatives considered**: Raising on malformed input — rejected by FR-007. Collecting and reporting errors — rejected: Assumption says no error-reporting mechanism in this version.

## R-4: De-duplication strategy

- **Decision**: Maintain a set of seen event IDs across the whole batch (global, not per user/kind/window). The **first well-formed occurrence** of an ID wins; every later occurrence of that ID is skipped, even if its content differs. Malformed rows never register their ID.
- **Rationale**: FR-003/FR-004 and the spec Edge Case ("first well-formed occurrence wins"). Global scope prevents redelivery inflation regardless of user/kind.
- **Alternatives considered**: Per-user or per-kind dedup — rejected by FR-004. Last-occurrence-wins — rejected; first-occurrence is the specified authority and keeps the result independent of arrival order for identical content (FR-005).

## R-5: Order-independence and output determinism

- **Decision**: Single O(n) pass building `dict[user] -> dict[kind] -> count`. The counting semantics make the result content-determined: for identical input content, any arrival order yields the same counts. When rendering a JSON representation (for tests/quickstart comparison), sort users and kinds so summaries are byte-identical.
- **Rationale**: FR-005 and SC-002 ("byte-identical summaries"). The aggregation itself is order-insensitive because each counted event contributes +1 to a fixed (user, kind) bucket.
- **Alternatives considered**: Sorting/normalizing input first — unnecessary extra pass; counting is already order-insensitive.

## R-6: Empty-input and empty-result behavior

- **Decision**: Empty input, all-malformed input, no events inside the window, or an inverted window all return an empty summary `{}` (no users, no kinds). Users with zero in-window events never appear (FR-009).
- **Rationale**: FR-008/FR-009; an empty dict is the natural "empty summary" for the `{user: {kind: count}}` shape and avoids error signaling.
- **Alternatives considered**: Returning `None` or raising — rejected by FR-008.

## R-7: Performance approach

- **Decision**: One linear pass; a `set` for seen IDs and nested dicts for counts. O(n) time, O(unique events) memory.
- **Rationale**: SC-005 requires sub-perceptible handling of thousands of events; a single pass with hash-set dedup trivially meets this.
- **Alternatives considered**: Sorting-based dedup (O(n log n)) — unnecessary.
