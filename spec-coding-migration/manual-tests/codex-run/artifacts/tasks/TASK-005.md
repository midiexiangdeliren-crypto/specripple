---
id: TASK-005
type: task
title: Implement password reset link expiry
status: active
depends_on: [REQ-003]
links: []
---

## Description

Implement password reset link issuance and expiry realizing REQ-003.

Issue a reset link when a registered email requests a password reset, and record the request time. Treat the link as valid for 60 minutes from that time: accept it strictly before the 60-minute boundary, and at or after the boundary reject it as expired without changing the password. A new reset request issues a new link with its own 60-minute window.

## Acceptance

- Given a registered email, when a reset is requested, then a reset link is sent and its request time is recorded.
- Given a reset link followed before 60 minutes have elapsed, when it is submitted, then the reset is accepted.
- Given a reset link followed at or after 60 minutes, when it is submitted, then it is rejected as expired and the password is unchanged.
- Given a new reset request, when it succeeds, then the new link carries its own 60-minute window independent of any earlier link.
