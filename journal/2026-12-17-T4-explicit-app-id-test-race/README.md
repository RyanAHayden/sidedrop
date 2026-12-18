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

- Reproduced on the old test: a copy of HEAD (scratchpad) with a 0.3 s sleep put into the stray thread's sync. Result below.
- Full gate on the fixed branch: result below.

## Not verified

none
