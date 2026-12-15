# Research: Correct Proration for Partial Billing Periods

## R-1: Day-count semantics

**Decision**: Half-open `[start, end)` day counting for both the billing period and the requested interval. Period length = `(period_end - period_start).days`; chargeable days = length of the intersection of the two half-open ranges.

**Rationale**: Matches the clarified spec (Session 2026-12-05): start day counts, end day does not; boundary-touching intervals have zero overlap and yield zero charge. Simple date subtraction in Python gives exactly this count.

**Alternatives considered**: Inclusive `[start, end]` counting (`+1` day) — rejected because it makes boundary-touching intervals charge one day and conflicts with the clarified answers.

## R-2: Clamping approach

**Decision**: `clamp_start = max(start, period_start)`, `clamp_end = min(end, period_end)`; chargeable days = `(clamp_end - clamp_start).days` if positive, else 0.

**Rationale**: Pure max/min on dates implements interval truncation to period boundaries (FR-003). A negative difference (disjoint ranges) is treated as zero chargeable days (FR-008), not an error.

**Alternatives considered**: Returning an error for zero overlap — rejected per clarification: no overlap simply means nothing is billable.

## R-3: Validation order and error conditions

**Decision**: Validate before computing, in this order:
1. `period_end <= period_start` → `ProrationError` (covers reversed AND zero-length period, FR-006/FR-009)
2. `end < start` → `ProrationError` (FR-007, raised even though clamping would hide it)

**Rationale**: One condition `period_end <= period_start` covers both FR-006 and FR-009 with distinct, descriptive messages. Interval validation uses strict `<` so a zero-length interval inside the period is valid and yields zero charge (per edge case).

**Alternatives considered**: Allowing zero-length periods (denominator zero → ZeroDivisionError) — rejected; spec requires a descriptive `ProrationError`.

## R-4: Rounding

**Decision**: `Decimal(monthly) * clamp_days / total_days` quantized with `ROUND_HALF_UP` to whole units (existing pattern already in `proration.py`, consistent with `money.py`).

**Rationale**: FR-005 requires nearest-unit rounding with exact halves up. Decimal avoids float artifacts; `ROUND_HALF_UP` matches both the spec and the codebase convention.

**Alternatives considered**: `round()` builtin — rejected (banker's rounding, rounds halves to even).

## R-5: Cap at full monthly amount

**Decision**: No explicit cap needed: `clamp_days <= total_days` always holds after clamping, so the ratio never exceeds 1 (FR-004 satisfied structurally).

**Rationale**: Clamping mathematically bounds chargeable days by the period length; an interval enclosing the period clamps to exactly the full period.

**Alternatives considered**: `min(result, monthly)` guard — unnecessary; adds code without effect.
