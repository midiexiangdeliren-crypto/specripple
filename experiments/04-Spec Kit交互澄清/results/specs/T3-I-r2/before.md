# Feature Specification: Correct Proration for Partial Billing Periods

**Feature Branch**: `001-feature`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Add correct proration for partial billing periods in src/pricing/proration.py, using calendar days and clamping the requested interval to the billing period."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Prorate a fully contained partial interval (Priority: P1)

A billing operator requests the charge for an interval that lies entirely inside one billing period (e.g., 10 of 30 days). The system returns the fraction of the monthly amount proportional to the number of calendar days in the requested interval.

**Why this priority**: This is the core purpose of the feature — every other behavior builds on a correct day-count based fraction for intervals within the period.

**Independent Test**: Can be fully tested by requesting a contained interval against a known period and verifying the returned amount equals monthly × (interval days ÷ period days), rounded to the nearest whole unit.

**Acceptance Scenarios**:

1. **Given** a billing period of 30 calendar days and a monthly amount, **When** an interval of 10 calendar days fully inside the period is requested, **Then** the result is one third of the monthly amount, rounded to the nearest whole unit.
2. **Given** a billing period and a monthly amount, **When** the requested interval equals the full billing period, **Then** the result equals the full monthly amount.

---

### User Story 2 - Clamp intervals that extend beyond the billing period (Priority: P2)

A caller submits a requested interval that starts before the billing period starts, ends after the billing period ends, or both. The system charges only for the portion of the interval that overlaps the billing period, as if the interval had been truncated to the period boundaries.

**Why this priority**: Real callers frequently pass service windows that straddle period boundaries; without clamping the amounts are wrong or the computation fails, so this is required for the feature to be usable in practice.

**Independent Test**: Can be fully tested by submitting intervals that overhang the period on one or both sides and verifying the charge matches the charge for the clipped interval.

**Acceptance Scenarios**:

1. **Given** a billing period, **When** the requested interval starts before the period start and ends inside the period, **Then** the charge is computed only for the days from the period start to the interval end.
2. **Given** a billing period, **When** the requested interval starts inside the period and ends after the period end, **Then** the charge is computed only for the days from the interval start to the period end.
3. **Given** a billing period, **When** the requested interval completely encloses the billing period, **Then** the result equals the full monthly amount.

---

### User Story 3 - Reject invalid inputs with clear errors (Priority: P3)

When a caller supplies an impossible period or interval (e.g., boundaries reversed), the request is rejected with a clear error instead of producing a nonsensical amount.

**Why this priority**: Error behavior protects correctness but is exercised only with malformed input; core value is already delivered by P1 and P2.

**Independent Test**: Can be fully tested by submitting reversed or degenerate boundaries and verifying a descriptive error is raised and no amount is returned.

**Acceptance Scenarios**:

1. **Given** a period whose end is before its start, **When** proration is requested, **Then** a descriptive error is raised and no amount is produced.
2. **Given** a valid period but a requested interval whose end is before its start, **When** proration is requested, **Then** a descriptive error is raised.

### Edge Cases

- What happens when the requested interval overlaps the billing period by zero days (starts on/after period end, or ends on/before period start)? The charge should be zero — needs confirmation whether zero is returned or an error is raised. [NEEDS CLARIFICATION: zero-overlap behavior — return zero charge or reject?]
- What happens when the requested interval shares only a boundary day with the period (e.g., interval end == period start)? [NEEDS CLARIFICATION: half-open day counting — does a boundary-touching day count as usage?]
- What happens when the requested interval is a single calendar day?
- How are months of different lengths (28–31 days) handled? Day counts follow the actual calendar, so the per-day fraction varies by month.
- What happens with repeated or identical period and interval boundaries (start == end)?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST compute the prorated amount as the monthly amount multiplied by the ratio of chargeable calendar days to the total number of calendar days in the billing period.
- **FR-002**: System MUST count days using actual calendar day differences (so periods of 28, 29, 30, or 31 days each use their true length).
- **FR-003**: System MUST clamp the requested interval to the billing period before counting chargeable days: days outside `[period_start, period_end)` MUST NOT be charged.
- **FR-004**: System MUST NOT charge more than the full monthly amount, even when the requested interval encloses the whole billing period.
- **FR-005**: System MUST round the prorated amount to the nearest whole monetary unit, with exact halfway values rounded up.
- **FR-006**: System MUST raise a descriptive error when the billing period boundaries are reversed (period end before period start).
- **FR-007**: System MUST raise a descriptive error when the requested interval boundaries are reversed (interval end before interval start), even if clamping would otherwise hide it.
- **FR-008**: System MUST [NEEDS CLARIFICATION: behavior when the clamped interval has zero chargeable days — return zero or raise an error?]

### Key Entities *(include if feature involves data)*

- **Billing Period**: The span a monthly amount covers, defined by a start date and an end date; its length in calendar days is the proration denominator.
- **Requested Interval**: The span the caller wants to charge for, defined by a start date and an end date; clamped to the Billing Period before day counting.
- **Monthly Amount**: The whole-unit amount covering one full billing period, from which partial charges are derived.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For any interval fully inside a billing period, the returned amount equals monthly × (interval days ÷ period days) rounded to the nearest unit, verified across periods of 28–31 days.
- **SC-002**: For intervals extending beyond the billing period on one or both sides, the returned amount equals the amount for the clamped interval — no charge for days outside the period.
- **SC-003**: Reversed period or interval boundaries always produce a descriptive error, never a computed amount.
- **SC-004**: No proration result ever exceeds the full monthly amount.

## Assumptions

- The monthly amount is a whole number of the smallest monetary unit; proration results are likewise whole units.
- Day counting is half-open `[start, end)`: the start day counts, the end day does not (consistent with the existing day-difference computation); boundary-touching semantics for zero-overlap cases are flagged for clarification.
- Rounding follows round-half-up to the nearest whole unit.
- This feature only changes proration behavior for partial billing periods; discounts, money handling, and importer behavior are out of scope.
- Callers already hold valid date values; date parsing and validation happen before this feature's logic.
