# F36 — queue the /sync re-sign fix

What I did: F36 was a follow-up to a control-session question ("Want me to queue the `/sync` fix as a task?"). The person answered "Yes, queue the fix and a test", and the control session had already queued it as B30 (Fix /sync re-sign: POST /sync still calls resign_and_notify(), deleted in C2, so the background thread dies with a NameError; switch to resign_logged() and add a test in test_app.py that POSTs /sync and asserts resign_logged runs). I checked B30 is on the plan with both the fix and the test in its text, so nothing else was needed; no code changed in F36 (the fix itself is B30's work).

Tried and failed: none.

**Not verified**: none.
