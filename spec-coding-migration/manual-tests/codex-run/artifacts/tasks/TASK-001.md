---
id: TASK-001
type: task
title: Implement login endpoint
status: active
depends_on: [REQ-001]
links: []
---

## Description

Implement POST /api/login realizing REQ-001.

Enforce the canonical REQ-001 password policy before issuing any session: at least 12 characters and no substring containing the complete local part of the user's email address (the text before @). Reject violations with a clear error, including for previously registered users. Do not create a session or trigger a login notification for a rejected attempt.

## Acceptance

- Given REQ-001 acceptance criteria, when the endpoint runs, then all cases pass.
- Given otherwise valid credentials for `alice@example.com`, when the 11-, 12-, and 13-character examples in REQ-001 are submitted, then only the 12- and 13-character examples issue a session.
- Given otherwise valid credentials with a password of at least 12 characters, when `alice` occurs at the beginning, middle, or end, then the endpoint returns a clear error and issues no session.
- Given a previously registered user with a noncompliant password, when a new login is attempted, then the same policy rejection applies.
- Given a policy-rejected attempt, when login completes, then no session is created and no login notification is sent.
