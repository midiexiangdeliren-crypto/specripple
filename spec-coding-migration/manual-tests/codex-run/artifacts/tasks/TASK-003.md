---
id: TASK-003
type: task
title: Implement notification sender
status: active
depends_on: [REQ-004]
links: []
---

## Description

Implement the notification email sender realizing REQ-004.

Send login notifications only for successful new-device logins with an issued session. Suppress notifications for attempts rejected under either REQ-001 password rule.

## Acceptance

- Given a policy-compliant login from a new device, when a session is issued, then a login notification email is sent.
- Given a policy-compliant login from a known device, when a session is issued, then no login notification is sent.
- Given a new-device login rejected under either REQ-001 password rule, when the attempt completes without a session, then no login notification is sent.
