---
id: TASK-001
type: task
title: Align shipping with the 129 yuan threshold
status: active
depends_on: [REQ-001]
links: []
---
## Description

The existing implementation in `app/shipping.py` realizes REQ-001 through
`shipping_cost`. Update free shipping to subtotals at or above 129 yuan and
preserve the flat 8 yuan fee below that threshold. Align implementation,
tests, and assertions with the changed requirement.

Source: `app/shipping.py`; `tests/test_shipping.py`; `README.md`; user onboarding request.
Source: user requirement change raising the free-shipping threshold from 99 to 129 yuan.

## Acceptance

1. **Given** the updated shipping implementation **When** `py -3 -m pytest -q` runs **Then** all five shipping tests pass, covering 129, 150, 98.99, 128.99, and 99 yuan subtotals with fees of 0, 0, 8, 8, and 8 yuan respectively.
2. **Given** the updated acceptance assertions and tests **When** verification runs before the implementation is synchronized **Then** the 128.99 and 99 yuan cases fail against the old threshold, while the unchanged 150 and 98.99 yuan cases pass.
3. **Given** the synchronized artifacts, implementation, tests, and assertions **When** the specripple detect gate at HIGH and verify run **Then** both exit 0.

## Change scope

The new threshold supersedes the onboarding-only restriction on code and test
edits. Update the comparison and executable acceptance evidence together.
Boundary inclusivity and stale free shipping in the 99 to below-129 yuan range
are the risks; the five acceptance cases cover them and preserve the flat fee.

## Status

Keep the task active while its upstream shipping requirement is active;
successful acceptance does not mark the dependency complete.

The acceptance command uses the Windows Python launcher with an explicit Python
3 selector to avoid the skill runtime environment, which does not include
pytest. It requires the project Python environment with pytest installed.
