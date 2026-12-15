# Research: Discount Rules with Caps and Strict Application Order

## R-1: Monetary representation and rounding

**Decision**: Represent amounts and caps as integers in minor units (2 decimal places), consistent with `src/pricing/money.py`. Percentage discounts are computed with `Decimal(current) * rate / 100`, then `.quantize(Decimal(1), ROUND_HALF_UP)` to a whole minor unit before being used for the running amount, the reported discount, and subsequent rules.

**Rationale**: Matches the clarified spec (round half up to whole minor unit, per-rule at application time) and the existing codebase convention (`money.py` uses integer minor units; `discounts.py` already quantizes with ROUND_HALF_UP).

**Alternatives considered**: float arithmetic (rejected: precision); Decimal end-to-end with deferred rounding (rejected: spec requires rounding per rule at application time); rounding only the final amount (violates FR-008).

## R-2: Validation and rejection semantics

**Decision**: Validate before applying anything, in one pass, raising `DiscountError` with a message identifying the offending rule. Reject: negative starting amount; unknown rule kind; percentage rate outside 0–100 inclusive; fixed amount that is non-positive or not a whole minor unit; negative cap. A cap of 0 is valid (well-formed, contributes zero). No silent skipping or partial application; the operation fails as a whole.

**Rationale**: Directly implements FR-001, FR-005, FR-009 and the session clarifications (rate >100 rejected; negative amount rejected; non-minor-unit fixed amount rejected without rounding).

**Alternatives considered**: skipping invalid rules (spec forbids); lazy per-rule validation interleaved with application (rejected: a later invalid rule would discard earlier work; validate-all-then-apply is simpler and matches "rejects as written").

## R-3: Cap and remaining-amount bounding

**Decision**: For each rule, `discount = min(raw_discount, cap if cap is not None else raw_discount, remaining_amount)`. Discounts never drive the amount below zero (FR-003, FR-007). Cap-equal-to-raw and zero-cap edge cases fall out naturally.

**Rationale**: Matches US1/US2 scenarios and edge cases; min-based bounding handles all cap/remaining interactions uniformly.

**Alternatives considered**: separate branches for capped/uncapped (more code, same result); post-hoc clamp of final amount (would misreport per-rule discounts).

## R-4: Result shape

**Decision**: Keep the existing signature `apply_rules(amount: int, rules: list[Rule]) -> tuple[int, list[tuple[str, int]]]` — final amount plus ordered `(code, discount)` pairs. `Rule` stays a frozen dataclass with `kind` ("percent" | "fixed"), `value: Decimal`, `cap: int | None`, `code: str`. Duplicate rules are each applied at their position.

**Rationale**: Preserves the current public API (FR-004); minimal change for callers; spec's Application Result maps 1:1.

**Alternatives considered**: returning a dataclass result object (unnecessary churn; no requirement calls for it); filtering duplicates (spec says apply each occurrence).
