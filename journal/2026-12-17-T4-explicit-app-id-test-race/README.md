# T4: make "sign_ipa keeps the explicit app IDs" robust

## What it raced

In the explicit App ID check, `A.subprocess.run` is swapped for a stub (`look`). Each call to the stub adds an entry to
`seen_in`, and the check reads the last two. Earlier, the `/sync` check (test_app.py, "CI trigger needs the token") posted
`/sync` once with the right token and **real threads**. The thread ran `sync_if_stale(0)` and then `resign_logged()`, which
re-signs `apps/Demo.ipa` through `A.subprocess.run`. On an idle machine that thread is done long before this check. Under load
it can run inside the stub's window. It then adds an extra entry (Demo's IDs) to `seen_in`, so `seen_in[-2:]` gets the wrong
pair, and the check fails at test_app.py:325.

All other background work before this check is waited on: the registration re-sign has `bg_idle`, and threads were off during
import.

## Fix

The 202 for the right token was already checked by a second post. That post runs the thread inline with
`sync_if_stale`/`resign_logged` stubbed. The first post was the only one that started a real thread, so I removed it. Nothing
is left running in the background past that point. No timeouts changed.

## Checks

- Tried first: a copy of the old test with a 0.3 s sleep in the stray thread's sync. It still passed, because the delay missed
  the window.
- Reproduced it for sure: the stray thread's sync waited until `A.subprocess.run` was the `look` stub, then went on. The old
  test then failed with `AssertionError` on the `pb_ids` assert. In that copy it is line 327, which is 325 plus the 2 lines added
  for the reproduction, so it is the same failure as in B45's merge gate.
- Full gate on the fixed branch (`uv run ... python test_app.py`): `ok`, exit 0. After the fix the race cannot happen: that
  point starts no thread at all.

## Not verified

none
