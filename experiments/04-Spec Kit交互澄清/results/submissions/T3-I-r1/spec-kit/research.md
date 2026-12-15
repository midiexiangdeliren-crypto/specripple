# Phase 0 Research: Proration

## R1: Day-counting convention

- **Decision**: Count days inclusively on both boundaries (a day counts if any part of it is covered), for both the requested interval and the billing period.
- **Rationale**: FR-004 and the spec assumptions mandate it; it eliminates off-by-one boundary errors and guarantees SC-003 (non-overlapping intervals covering a period sum exactly to the full price).
- **Alternatives considered**: Half-open `[start, end)` (current buggy code) — double-counts nothing but mismatches the spec's "any portion of a day" rule; exclusive end makes boundary-exact intervals off by one.

## R2: Clamping strategy

- **Decision**: Clamp the requested interval to `[max(start, period_start), min(end, period_end)]` before counting billable days; if the clamped start exceeds the clamped end, billable days = 0.
- **Rationale**: FR-003/FR-005; a single clamp handles both out-of-bounds cases and the non-overlap case (including inverted intervals, FR-008) without special branches.
- **Alternatives considered**: Raise on out-of-bounds input — rejected (US-2 requires clamping, not errors); raise on inverted interval — rejected by clarification (return zero).

## R3: Rounding

- **Decision**: Compute `Decimal(period_price) * billable_days / period_days` exactly, quantize once with `ROUND_HALF_UP` to integer minor units.
- **Rationale**: FR-007; matches the minor-unit convention in `src/pricing/money.py`. Single rounding avoids compounding error.
- **Alternatives considered**: float arithmetic — rejected (precision/rounding determinism); per-day rounding then summing — rejected (intermediate rounding forbidden).

## R4: Calendar-length handling

- **Decision**: Period length is derived from the actual dates (`(period_end - period_start).days + 1`), so 28/29/30/31-day months and leap years need no special code.
- **Rationale**: FR-006; stdlib `date` arithmetic handles leap years.
- **Alternatives considered**: Fixed 30-day month assumption — rejected by FR-006.

## R5: Zero-price and degenerate periods

- **Decision**: If the period price is 0, return 0 immediately. A degenerate period (start == end) is a valid 1-day period; a period with start > end is treated as invalid input yielding zero (same rule as inverted requested interval).
- **Rationale**: Edge cases in the spec; keeps the function total (no exceptions for monetary-result paths).
- **Alternatives considered**: Raising `ProrationError` for degenerate inputs — rejected by the clarified zero-charge preference.
