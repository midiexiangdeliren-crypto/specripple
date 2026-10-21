---
id: TASK-002
type: task
title: Implement session storage
status: active
depends_on: [REQ-002]
links: []
---

## Description

Implement server-side session storage realizing REQ-002.
Persist only sessions issued after the REQ-001 credential and password-policy
checks pass; do not create a stored session for a rejected login. Preserve
already-active sessions across restarts without revalidating passwords.

## Acceptance

- Given a successful policy-compliant login, when the app restarts, then its stored session is restored.
- Given a password-policy rejection, when the app restarts, then no session from that attempt exists to restore.
- Given an already-active session, when the app restarts after the policy changes, then the session remains active.
