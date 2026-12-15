# Phase 0 Research: Kind-Filtered Event Summarization

Feature branch: `001-feature` | Date: 2026-12-06

All NEEDS CLARIFICATION items from Technical Context are resolved below. There were no external unknowns: the change is fully specified by `specs/001-feature/spec.md`, BRIEF.md, and the established contract in `previous-spec/contracts/summarize.md`.

## R-1: Parameter shape and default

- **Decision**: `summarize(events, start, end, *, kinds=None)`. Keyword-only via `*`, default `None`.
- **Rationale**: FR-101 and BRIEF.md explicitly require a keyword-only optional argument; `None` as default distinguishes "no restriction" (FR-102) from "restrict to nothing" (FR-106) — an empty collection default would make FR-106's semantics the accidental default and break every existing caller.
- **Alternatives considered**: Default `set()` — rejected: would invert FR-106 semantics and violate FR-102. Positional parameter — rejected: BRIEF requires keyword-only, and keyword-only prevents accidental binding by existing positional calls.

## R-2: None vs empty-set semantics

- **Decision**: `kinds is None` → skip filtering entirely (established path). `kinds` empty (any empty collection) → return `{}` immediately (no event can be selected). Non-empty → filter by membership.
- **Rationale**: FR-102 and FR-106 are deliberately distinct; the brief defines empty set as "returns no counts", not "unfiltered". An early return for the empty case is equivalent to per-row membership failure but clearer and cheaper; either is observable-equivalent since no IDs are claimed either way.
- **Alternatives considered**: Treating empty set as "no restriction" — rejected by FR-106 and BRIEF.

## R-3: Filter-before-dedup ordering

- **Decision**: Per-row processing order is: (1) well-formedness validation, (2) kind-membership filter (only when `kinds` is non-empty), (3) dedup against seen IDs, (4) window check, (5) count. Crucially, an event dropped by the kind filter MUST NOT add its ID to the seen set, and dedup is checked AFTER the kind filter.
- **Rationale**: FR-104 and BRIEF: unselected events must not "suppress a selected event with the same ID". If filtering happened after dedup, `("e1", "alice", "logout", 5)` followed by `("e1", "alice", "login", 5)` with `kinds={"login"}` would wrongly drop the login occurrence. FR-105 still holds: among selected occurrences, first well-formed wins.
- **Alternatives considered**: Filter after dedup — rejected: violates FR-104/SC-103. Dedup scoped per kind — rejected: changes established dedup semantics (FR-105 keeps global-by-ID among selected events).

## R-4: Membership test and collection type

- **Decision**: Use plain membership (`kind in kinds`) against whatever collection the caller passes; do not copy/normalize or require a set. Only check membership when `kinds` is non-empty.
- **Rationale**: Spec Assumption: membership is what matters; set/list/tuple/frozenset all acceptable. Normalizing (e.g., `set(kinds)`) could fail on generators/iterables with no `len`, and copying adds cost for large `kinds`; the caller controls performance by passing a set (plan Performance Goals).
- **Alternatives considered**: Coercing to `set(kinds)` — rejected: unnecessary, may fail for arbitrary iterables without defined length semantics, and the brief specifies "empty set" semantics which are fully captured by falsiness.

## R-5: Malformed rows and kinds

- **Decision**: Malformed-row validation is unchanged and runs before kind filtering: a malformed row is silently skipped regardless of whether its would-be kind matches `kinds`. A malformed row never claims its ID (established rule, unchanged).
- **Rationale**: FR-107; keeps the composed pipeline predictable: validate → filter → dedup → window → count.
- **Alternatives considered**: Filtering by kind before validation — rejected: kind may be non-str/malformed; validation must remain the first gate.

## R-6: Window interaction

- **Decision**: Window logic untouched: an event must satisfy both the kind selection (when provided) and `start <= minute <= end` to count. Inverted window still yields `{}`.
- **Rationale**: FR-108; the change only adds a selection predicate upstream of counting.
- **Alternatives considered**: None — the brief explicitly forbids changing window behavior.

## R-7: Backward compatibility verification approach

- **Decision**: The no-`kinds` code path must be behaviorally identical to the previous implementation; when `kinds` is `None` the filter step is skipped entirely rather than emulated with an always-true predicate (avoiding even trivial overhead and any accidental behavioral drift).
- **Rationale**: FR-102/SC-101 require exact preservation; skipping the step makes equivalence structurally evident.
- **Alternatives considered**: Unified path with an always-pass predicate — rejected: obscures the compatibility guarantee for no benefit.
