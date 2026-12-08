# F51 Waiting iPhones are re-checked in the background

An iPhone in waiting.json (B29) was only re-checked with Apple on a page load (`retry_waiting`), so a phone that Apple
enabled sat unregistered until someone opened a page of the site. Now a background thread runs `retry_waiting()` every
5 minutes while the waiting list is not empty, so a phone gets into the profile and signing is asked without a page load.

## What I did
- app.py: `WAITING_EVERY = 300`. `waiting_watch()` starts `waiting_loop()` in a daemon thread unless one is running
  (`waiting_bg` flag under `waiting_bg_lock`). `set_waiting(udid, name)` calls it when it adds an iPhone. At import, a
  non-empty waiting.json starts it too, so a restart keeps watching.
- `waiting_loop()` naps in 1-second slices until `WAITING_EVERY` has passed, runs `retry_waiting()`, and ends when
  WAITING is empty. The end is checked under the lock, so a `set_waiting` that races it starts a new thread.
- test_app.py: a block after the B29 checks, with `WAITING_EVERY = 0.05` and Apple faked as ENABLED, and no page load.
  The thread empties WAITING, the UDID is in the profile, signing is asked once, and the thread ends.
- Gate passes.

## Not done
- The web push ("Your iPhone is ready: open SideDrop to install apps"). SideDrop has no web push any more: C2
  (2026-11-20) removed it with the update alerts (pywebpush, vapid.pem, push.json, /push, /sw.js, the permission prompt),
  so there is no subscription to send to. Bringing it back is a new dependency, a service worker and a subscribe prompt,
  beyond app.py and test_app.py. Filed as F52 (later, parked for the person).
- `profile_catch_up` is not moved into the thread. The task asked only for `retry_waiting`, and `sync_loop` already runs
  `profile_catch_up` hourly when sources are configured.

## Not verified
- The 5-minute timing against Apple's live API: no waiting iPhone exists here. The test uses a fake ASC and a 0.05 s interval.
- The push, since none was built.

Next: F52 if the person wants the push back.
