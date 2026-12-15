# Implementation Plan: Discount Rules with Per-Rule Caps and Strict Application Order

**Branch**: `001-feature` | **Date**: 2026-12-05 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-feature/spec.md` (clarified 2026-12-05; no [NEEDS CLARIFICATION] markers remain).

## Summary

Extend `src/pricing/discounts.py` so `apply_rules` applies caller-supplied rules in strict order against the remaining amount, enforces an optional per-rule cap (whole minor units) on each rule's contribution, rounds percentage discounts half-up to minor units before capping, floors the final amount at zero, stops early when the remaining amount reaches zero, and raises `DiscountError` (visible rejection, no priced result) for any rule that cannot be applied as written. Returns `(final_amount, [(code, discount), ...])`.

## Technical Context

**Language/Version**: Python 3 (uses `from __future__ import annotations`, `int | None` syntax; stdlib only)
**Primary Dependencies**: None (stdlib `decimal` for half-up rounding, matching `src/pricing/money.py`)
**Storage**: N/A
**Testing**: pytest (project convention; tests under `tests/`)
**Target Platform**: Any Python 3.10+ runtime (library module)
**Project Type**: Library (single pricing package)
**Performance Goals**: N/A (in-memory arithmetic on int minor units)
**Constraints**: Deterministic, reproducible results (SC-003); no floating-point arithmetic in discount paths
**Scale/Scope**: Single module `src/pricing/discounts.py`; no new dependencies

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` is an unratified template (placeholders only); no project-specific gates are active. No violations to record.

## Project Structure

### Documentation (this feature)

```text
specs/001-feature/
├── plan.md              # This file
├── contracts/
│   └── discounts.md     # Public API contract for apply_rules / Rule / DiscountError
└── checklists/requirements.md
```

(research.md, data-model.md, and quickstart.md are folded into this concise plan and the contract per stage instructions.)

### Source Code (repository root)

```text
src/pricing/
├── discounts.py         # Target module: Rule, apply_rules, DiscountError (existing)
└── money.py             # Reference: minor-unit conventions, ROUND_HALF_UP precedent
tests/
└── (unit tests for discounts behavior)
```

**Structure Decision**: Single-package layout already in place; all changes confined to `src/pricing/discounts.py` plus tests. No new packages.

## Key Design Decisions (Phase 0 research, consolidated)

1. **Rejection mechanism** — Decision: raise `DiscountError` (existing subclass of `ValueError`, src/pricing/discounts.py:9). Rationale: FR-008 requires a visible rejection with no priced result; the module already defines this exception and the spec defers error presentation to module conventions. Alternatives: result objects with error fields (rejected: changes return contract and invites silently ignoring errors), silent skip (forbidden by FR-007).

2. **Rule validity ("applicable as written")** — Decision: validate at application time before computing anything: `kind` must be `"percent"` or `"fixed"`; `value` must be defined and non-negative (for `fixed`, a whole non-negative minor-unit amount; for `percent`, a non-negative number); `cap`, if present, must be a non-negative whole number of minor units (`int`; a `bool` is not accepted as an int). Any violation raises `DiscountError`. Contradictory/undefined definitions are rejected per FR-007/FR-008. Alternatives: dataclass `__post_init__` validation (rejected for this stage: keeps `Rule` a plain value object and rejection happens at the documented operation boundary; behavior for callers is identical).

3. **Cap semantics** — Decision: `cap` is always an int count of minor units, applied to the discount after the rule's initial calculation (and after half-up rounding for percent rules). Cap of 0 is valid: rule runs, contributes 0, appears in the breakdown. Per FR-003/FR-004/FR-011. This removes the current code's implicit cap-at-remaining as the only limit and adds the explicit cap check.

4. **Rounding** — Decision: percent discount computed in `Decimal` (`Decimal(remaining) * value / 100`), quantized `ROUND_HALF_UP` to whole minor units immediately after the initial calculation and before the cap is applied (FR-012). Fixed discounts must already be whole minor units. Mirrors the rounding precedent in `src/pricing/money.py:29`.

5. **Ordering and remaining amount** — Decision: strict supplied order, no reorder/dedup (FR-006). Each rule's discount is computed against the amount remaining after previously applied rules (FR-005). If a rule's (capped) discount would exceed the remaining amount, the contribution is limited to the remaining amount, the remaining amount reaches 0, and application stops immediately — later rules are not evaluated and do not appear in the breakdown. This early stop is not a rejection (clarification 2026-12-05).

6. **Zero-floor** — Decision: because contributions are limited to the remaining amount, the final amount can never go negative; the FR-009 floor at zero holds structurally, and the floor-vs-stop clarification resolves to the early-stop behavior above. A rule whose contribution is limited by the remaining amount still appears in the breakdown with its (limited) contribution.

7. **Empty rule set** — Decision: return `(amount, [])` unchanged (FR-010). Already satisfied by loop structure.

## Data Model (Phase 1, condensed)

**Discount Rule** (`Rule`, frozen dataclass — unchanged fields):
- `kind: str` — `"percent"` or `"fixed"`
- `value: Decimal` — percent number (percent rules) or whole minor units (fixed rules)
- `cap: int | None` — optional maximum contribution in minor units; `None` = uncapped
- `code: str` — identifier used in the per-rule breakdown

Validation rules: see Key Design Decision 2. No state transitions (rules are immutable value objects).

**Application Result** (`tuple[int, list[tuple[str, int]]]` — unchanged shape):
- `final_amount: int` — whole minor units, never negative
- `breakdown: list[tuple[str, int]]` — one `(rule.code, contribution)` pair per applied rule, in application order; excludes rules after an early stop

No new entities; no persistence.

## Complexity Tracking

No constitution violations; no complexity justifications required.
