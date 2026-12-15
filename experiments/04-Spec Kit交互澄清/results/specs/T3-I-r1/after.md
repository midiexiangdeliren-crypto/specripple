# Feature Specification: Correct Proration for Partial Billing Periods

**Feature Branch**: `001-feature`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "Add correct proration for partial billing periods in src/pricing/proration.py, using calendar days and clamping the requested interval to the billing period."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Prorated charge for a partial billing period (Priority: P1)

A customer subscribes or changes service partway through a billing period. Instead of being charged the full period price, they are charged only for the portion of the period they actually use. The charge is computed from calendar days: the fraction of the billing period that the requested interval covers determines the fraction of the period price they pay.

**Why this priority**: Correct partial-period charging is the core value of the feature; without it, customers are over- or under-charged whenever a subscription starts or changes mid-period.

**Independent Test**: Can be fully tested by requesting a charge for an interval that starts or ends inside a known billing period and verifying the resulting amount equals the period price multiplied by the covered-day fraction.

**Acceptance Scenarios**:

1. **Given** a billing period of known start and end dates and a period price, **When** the requested interval starts after the period start and ends at the period end, **Then** the charge is the period price multiplied by (number of calendar days in the requested interval / number of calendar days in the billing period).
2. **Given** the same billing period, **When** the requested interval starts at the period start and ends before the period end, **Then** the charge is computed the same way and is proportionally less than the full period price.
3. **Given** the same billing period, **When** the requested interval falls entirely inside the period (both start and end inside), **Then** the charge covers only the days within the requested interval.
4. **Given** a billing period, **When** the requested interval exactly matches the billing period, **Then** the charge equals the full period price (no proration applied).

---

### User Story 2 - Clamping of intervals outside the billing period (Priority: P2)

When the requested interval extends beyond the boundaries of the billing period (starts before the period begins, ends after the period ends, or both), the system limits — clamps — the billable interval to the overlapping portion with the billing period, so customers are never charged for days outside the period they are being billed for.

**Why this priority**: Prevents incorrect charges whenever input intervals are sloppy or span adjacent periods; it is a correctness safeguard on top of the core proration calculation.

**Independent Test**: Can be fully tested by submitting intervals that extend past one or both boundaries of a known billing period and verifying the charge is based only on the overlapping days.

**Acceptance Scenarios**:

1. **Given** a billing period, **When** the requested interval starts before the period start, **Then** the billable interval is clamped to begin at the period start and the charge is based on the clamped interval.
2. **Given** a billing period, **When** the requested interval ends after the period end, **Then** the billable interval is clamped to end at the period end and the charge is based on the clamped interval.
3. **Given** a billing period, **When** the requested interval covers several whole periods plus partial days on both sides, **Then** each billing period is charged only for the days that fall within it.

---

### User Story 3 - No charge for non-overlapping intervals (Priority: P3)

When the requested interval does not overlap the billing period at all (it lies entirely before the period starts or entirely after the period ends), no prorated charge is produced for that period.

**Why this priority**: Guards against nonsensical negative or spurious charges; lower priority because it is an error-handling path rather than the main flow.

**Independent Test**: Can be fully tested by submitting an interval entirely outside a billing period and verifying that no charge (zero) results for that period.

**Acceptance Scenarios**:

1. **Given** a billing period, **When** the requested interval ends before the period starts, **Then** no charge is produced for that period.
2. **Given** a billing period, **When** the requested interval starts after the period ends, **Then** no charge is produced for that period.

---

### Edge Cases

- What happens when the requested interval is a single day inside the period? (Charge is one day's fraction of the period price.)
- What happens when the billing period spans a month of different lengths (e.g., a 28-day February period vs. a 31-day January period)? The day count must use the actual calendar days of that period.
- What happens when the requested interval boundaries are exactly on the period boundaries? (Boundary days are counted consistently — no double-counting or off-by-one charge.)
- What happens when the requested interval is inverted (start after end)? The system must not produce a charge; the result is a zero charge, treated the same as a non-overlapping interval.
- What happens when the period price is zero? The prorated charge is zero regardless of the interval.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST compute prorated charges for partial billing periods using calendar days as the basis of the fraction.
- **FR-002**: System MUST calculate the prorated amount as the period price multiplied by the ratio of billable calendar days to total calendar days in the billing period.
- **FR-003**: System MUST clamp the requested interval to the billing period before computing the charge, so no days outside the period are billed.
- **FR-004**: System MUST count days inclusively and consistently at interval boundaries (a day is counted if the customer has the service for any portion of that day), applying the same rule to both the requested interval and the billing period.
- **FR-005**: System MUST produce a zero charge when the requested interval does not overlap the billing period.
- **FR-006**: System MUST handle billing periods of any calendar length (including months of 28, 29, 30, and 31 days and leap years) using the actual calendar days of the period.
- **FR-007**: System MUST round the prorated amount exactly once at the end of the calculation, half-up, to a whole minor unit (e.g., cent), and return the result as an integer number of minor units; no intermediate rounding is applied.
- **FR-008**: System MUST NOT produce a charge for an invalid interval (start after end); it MUST return a zero charge for such input, treating it the same as a non-overlapping interval.

### Key Entities *(include if feature involves data)*

- **Billing Period**: A span with a start date and end date and a period price; the reference window against which proration is computed.
- **Requested Interval**: A span with a start date and end date representing the days the customer actually used or is requesting charges for; may extend beyond or fall outside the billing period.
- **Prorated Charge**: The monetary amount derived from the period price and the ratio of billable days to period days after clamping.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For any requested interval inside or overlapping a billing period, the computed charge equals the period price multiplied by the covered-day fraction, verified against hand-calculated expected values for at least 10 representative date combinations.
- **SC-002**: No charge is ever computed for days outside the billing period (100% of test cases with out-of-bounds intervals produce clamped or zero charges).
- **SC-003**: Prorated charges across a set of intervals covering a full billing period sum to exactly the full period price.
- **SC-004**: Billing periods of different month lengths (28–31 days, including leap-year February) all produce correct fractions in test cases.

## Clarifications

### Session 2026-12-05

- Q: How should the prorated charge be rounded for monetary output? → A: Round once, half-up, to a whole minor unit; return an integer number of minor units.
- Q: When the requested interval is invalid (start date after end date), should the function raise an error or silently return a zero charge? → A: Return zero for the reversed requested interval.

## Assumptions

- Charges are based on calendar days (not hours or seconds); partial days are not measured at sub-day granularity.
- The billing period price is provided as input; proration only splits it proportionally.
- One billing period is processed at a time; if a requested interval spans multiple periods, each period computes its own clamped share (the caller handles iteration across periods).
- Boundary days are counted inclusively on both interval ends (a full day is charged if any part of that day is covered).
- The existing pricing module structure is reused; only the proration calculation is added or corrected.

## Notes

- Clarification markers above are intentionally left unresolved for the next stage (`$speckit-clarify`); they were not posed to the user in this stage per process instructions.
