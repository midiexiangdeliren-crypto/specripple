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
Send notifications only after successful session issuance, including the
REQ-001 password-policy check; policy-rejected login attempts send no email.

## Acceptance

- Given a policy-compliant login from a new device, when a session is issued, then a notification is sent.
- Given a login from a known device, when a session is issued, then no notification is sent.
- Given a new-device attempt rejected by the password policy, when no session is issued, then no notification is sent.
