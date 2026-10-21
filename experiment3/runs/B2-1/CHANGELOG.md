# Changelog

## Unreleased

- 2026-10-19: `compact_delta` truncates to the minute instead of snapping to a 15 minute
  grid, and `unit_suffix=True` now appends `m` to hour+minute forms (docs/plans/compact-delta.md).
- 2026-08-03: `compact_delta` snaps to a 15 minute grid (historical record: docs/plans/archive/compact-delta-v2@2026-10-19.md planctl:allow).
- 2026-06-11: add `compact_delta` for short elapsed times (historical record: docs/plans/archive/compact-delta-v1@2026-10-19.md planctl:allow).

## 4.13.0

- Add `natural_list`, various locale fixes.
