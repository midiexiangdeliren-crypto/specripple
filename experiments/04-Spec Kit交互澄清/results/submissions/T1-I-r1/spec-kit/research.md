# Research: Exact Multi-Currency Money Operations

All NEEDS CLARIFICATION items were resolved in the spec's clarification session (2026-12-05); none remain. Decisions recorded below.

## D1: Over-precise parse handling

- **Decision**: `parse_amount` rejects input with more decimal places than the currency exponent, raising `AmountError`. No rounding mode or option.
- **Rationale**: Clarification Option A; silent rounding corrupts ledgers (SC-001).
- **Alternatives considered**: caller-chosen rounding mode (rejected: no opt-in per FR-001); truncation (rejected: destroys money).

## D2: Exactness check mechanics

- **Decision**: Reject based on the parsed `Decimal`'s exponent relative to the currency exponent, after normalising (removing trailing zeros) so `"1.200"` for KWD stays valid.
- **Rationale**: Spec edge case requires trailing-zero inputs like `"1.200"` for KWD to be accepted; `"0.001"` for USD (smaller than one minor unit but over-precise) must be rejected.
- **Alternatives considered**: string-suffix inspection (fragile for scientific-notation Decimals like `"1e-3"`); `Decimal.as_tuple` after `normalize()` handles all forms uniformly.

## D3: Allocation algorithm

- **Decision**: Integer largest-remainder on minor units: `share_i = amount * w_i / total_w`; floor each share, distribute the leftover units one-by-one to the parts with the largest fractional remainders, ties broken by earliest input position.
- **Rationale**: Clarification Option A (FR-006); guarantees FR-004 (exact conservation) and FR-005 (whole minor units).
- **Alternatives considered**: rounding half-up per part (does not conserve total); banker's rounding per part (does not conserve total).
- **Negative amounts**: split `abs(amount)` with the same rule, then negate every part (Clarification Option C, FR-006a). Largest-remainder orderings are computed on absolute shares, so `allocate(-100, [1,1,1])` mirrors `allocate(100, [1,1,1])`.
- **Weight arithmetic**: pure integer arithmetic (`divmod` on `amount * w_i` and `total_w`) — no floats, no Decimal, exact for arbitrarily large amounts.

## D4: Conversion rounding

- **Decision**: Compute the exact converted value as a `Decimal` (exact for rational rates expressed as Decimal), then apply one `quantize` with `ROUND_HALF_EVEN`.
- **Rationale**: Clarification Option C (FR-010): round once, half-even ties (1001 USD → 500.5 EUR → 500). `Decimal` rate math is exact for decimal literals like `0.5`, avoiding float error that could misplace a tie.
- **Alternatives considered**: float math (risk of double rounding at ties); integer-only cross-multiplication (rate is caller-supplied and may be non-terminating in binary, so Decimal is the exact carrier).
- **Validation**: rate must be `> 0` (reject `0` and negatives with `AmountError`, FR-008a); unknown currency codes rejected via existing `exponent_of` behaviour (FR-011).

## D5: Different-exponent conversions (edge case)

- **Decision**: Formula `target_minor = source_minor / 10^source_exp * rate * 10^target_exp`, computed in one Decimal expression and quantized once to the target exponent.
- **Rationale**: Spec edge case (USD→JPY, USD→KWD); single-expression evaluation prevents intermediate rounding.
- **Same-currency conversion**: allowed; with rate 1 it returns the input unchanged (rate validation still applies).

## D6: Overflow / large amounts (edge case)

- **Decision**: Python ints are arbitrary precision; Decimal context precision is raised implicitly sufficient for multiplication of a single amount by a rate — inputs are caller-supplied integers, no fixed-width overflow path exists.
- **Rationale**: Spec edge case about integer overflow boundaries; in Python this is a non-issue for ints, and Decimal localcontext is used for conversion to keep results exact regardless of global context precision.
