# Changelog

## Unreleased

- 2026-10-19: `compact_delta` truncates to the minute, never rounds, and honours
  `unit_suffix` (docs/plans/compact-delta.md).
- 2026-08-03: `compact_delta` snaps to a 15 minute grid; superseded 2026-10-19
  (docs/plans/archive/compact-delta-v2@2026-10-19.md). <!-- planctl:allow: historical entry -->
- 2026-06-11: add `compact_delta` for short elapsed times; superseded 2026-10-19
  (docs/plans/archive/compact-delta-v1@2026-10-19.md). <!-- planctl:allow: historical entry -->

## 4.13.0

- Add `natural_list`, various locale fixes.
