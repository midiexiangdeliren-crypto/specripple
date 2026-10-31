# SPEC-502 discount stacking

Status: active. Scope: `src/pricing/discounts.py` only. You may add tests; do not change
the existing tests. The public `Rule` shape and `apply_rules` signature stay the same.

## R1 — order is the declared order

Rules are applied in the order they appear in the list. This is deliberate: a fixed
discount before a percentage produces a different result from the same two rules in the
opposite order, and both are legitimate. Do not sort or optimize the rule list.

## R2 — one discount at a time

For each rule, the discount is computed against the **current** amount (the amount left
after the previous rules), rounded half-up to whole minor units for percentages.

- `percent`: `value` must be between 0 and 100 inclusive. The discount is
  `round_half_up(current * value / 100)`.
- `fixed`: `value` must be a non-negative whole number of minor units.
- `cap`, when not `None`, is a non-negative whole number of minor units and limits the
  discount of that rule after the percentage/fixed amount has been computed.
- A discount never exceeds the current amount; the current amount never goes below zero.

## R3 — stop when the amount reaches zero

When the current amount becomes zero, application stops. Later rules are not evaluated
and do not appear in the returned entries. Entries for rules that were applied, including
a zero discount, are returned as `(code, discount)` in application order.

## R4 — invalid rules are errors, not silent skips

`DiscountError` is raised for: an unknown `kind`, a percentage outside 0..100, a negative
`fixed` value, a `fixed` value that is not a whole number, a negative `cap`, or a negative
starting amount. An empty rule list returns the starting amount and an empty entry list.

## Acceptance

Behavior is judged by running the reviewer's acceptance suite against this repository.
The suite is not part of the repository.
