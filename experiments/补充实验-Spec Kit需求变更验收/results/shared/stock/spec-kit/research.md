# Phase 0 Research: Minimum Stock Floors

All questions were resolved from the change spec (specs/001-feature/spec.md), the existing contract (previous-spec/contracts/api.md), and the current `app.py` implementation; no open unknowns remain.

## R1: Parameter shape and placement

- **Decision**: `minimum_stock=None`, keyword-only, a `dict[str, int]` mapping SKU → floor. `None` or `{}` both mean "no floors anywhere".
- **Rationale**: BRIEF.md fixes keyword-only and "mapping"; defaulting to `None` preserves the original call form exactly (SC-009). Keyword-only prevents positional callers from silently misinterpreting the new argument.
- **Alternatives considered**: A second optional positional parameter — rejected, breaks call-site clarity and the keyword-only requirement.

## R2: Where the floor check sits in the evaluation order

- **Decision**: The floor check replaces nothing and precedes nothing new: it is evaluated at the exact stage of the existing `insufficient_stock` check, as an additional condition. Effective evaluation per request remains: `invalid_request` → `unknown_sku` → `already_handled` → floor/sufficiency (`insufficient_stock` if `quantity > remaining - floor`), else `reserved`.
- **Rationale**: FR-012/FR-016 require the existing `insufficient_stock` outcome and the same evaluation stage. Merging into one condition keeps a single rejection path and preserves statuses for earlier checks (an invalid or unknown request never reports `insufficient_stock`).
- **Alternatives considered**: A separate `floor_breached` status — rejected; BRIEF.md explicitly says use the existing `insufficient_stock` outcome.

## R3: Floor comparison semantics

- **Decision**: Accept the request iff `remaining_stock[sku] - quantity >= floor` for floored SKUs; reject otherwise. Equivalently: `quantity > remaining - floor` → `insufficient_stock`.
- **Rationale**: Spec FR-012 ("would bring remaining stock below the floor") — equality with the floor is acceptable, going below is not. A floor of 0 reduces to `quantity > remaining`, i.e., the original rule (FR-014).
- **Alternatives considered**: Strict `> floor` (floor is a hard minimum +1) — rejected; "below the floor" means below, not at.

## R4: Floor validation and failure style

- **Decision**: Validate the whole mapping up front, before the request loop: every value must be an `int` (booleans excluded), `>= 0`. Any violation fails fast with `ValueError` before any request is processed — no outcomes, no state change.
- **Rationale**: Spec FR-015 (reject invalid configuration up front) and Assumptions (invalid floors are caller programming errors, consistent with the existing contract's stance that malformed top-level inputs may raise naturally).
- **Alternatives considered**: Per-request `invalid_request` outcomes — rejected; a broken configuration is not a per-request problem and half-processing a misconfigured batch would be worse.

## R5: Interaction with existing session-continuation logic in app.py

- **Decision**: Floors apply to the working stock available at processing time, whatever session path produced it. Floor validation runs before session reconstruction side effects are observable (validation raises before any state is committed). Floors are not remembered across calls.
- **Rationale**: Spec Assumptions (floors evaluated against remaining stock at processing time; floors are per-call). This keeps the change orthogonal to the session-continuation behaviour already present in `app.py`.
- **Alternatives considered**: Persisting floors into session state — rejected; out of scope per spec Assumptions.

## R6: Compatibility verification approach

- **Decision**: When `minimum_stock` is `None`/`{}` the floor branch is a no-op by construction (`quantity > remaining - 0` ≡ original condition); the original pre-existing test scenarios remain the compatibility check (SC-009).
- **Rationale**: Guarantees SC-009 without duplicated logic or feature flags.
- **Alternatives considered**: A separate code path when the option is omitted — rejected; unnecessary duplication and drift risk.
