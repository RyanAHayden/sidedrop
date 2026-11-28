# B30 Fix /sync re-sign

- `POST /sync`'s background run called `resign_and_notify()`, which C2 removed; it now calls `resign_logged()`
  (app.py, `sync_now`).
- test_app.py: after the token checks, POST /sync again with `Thread.start` running the target in line and
  `sync_if_stale` / `resign_logged` stubbed; asserts the steps are sync(0) then resign.
- Ran the gate with the new test before the fix: it failed (the NameError surfaced as a 500, so the 202 assert
  failed). After the fix: passes.

**Not verified**: a real CI-triggered /sync on the server re-signing a new release (no deploy from a task slot).
