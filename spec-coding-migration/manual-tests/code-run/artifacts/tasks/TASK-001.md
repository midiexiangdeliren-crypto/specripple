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
In the current application, enforce the policy in `app/login.py` through
`check_credentials` and `login`: require at least 12 Unicode code points and
reject a literal, case-sensitive occurrence of the email local part before
issuing a session. Keep `login failed` for wrong, unknown, or policy-rejected
credentials. Replace the noncompliant sample password with a compliant one.
Extend `tests/test_login.py` and retain its command assertion in `assertions.yaml`.

## Acceptance

- Given REQ-001 acceptance criteria, when the endpoint runs, then all cases pass.
- Given the executable acceptance checks, when `python tests/test_login.py` runs, then length boundaries, Unicode character counting, local-part positions and literal matching, and wrong or unknown credentials all pass.
- Given a stored password that violates the policy, when the same password is submitted, then both credential checking and login reject it without issuing a session.
