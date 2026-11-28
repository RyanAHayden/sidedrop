# F43: Upload your IPAs on Manage

Status: done. The admin uploads IPAs from **Settings → Manage → Your IPAs** instead of copying them into `data/apps/`.
Each one is signed at once, and the page lists them with their kind, size and state, and a DELETE button.

## Why

Until now the admin's own IPAs only got in by hand: copy them into `data/apps/` and wait for the next page load to sign
them. F13's Files for Friends page already has a background, per-file upload with progress, so the same thing works for
IPAs.

## What was done

- app.py:
  - own_ipas() lists the IPAs in data/apps/ that came from the admin, not from an App Sources sync. own_ipa_state()
    gives the state: Signed, Signing…, Signed once an Apple TV is registered, or Signed once an iPhone registers.
  - sign_uploads_now() signs a new upload at once, with the iPhones' profile or the Apple TVs' profile, by the kind
    (is_tvos_ipa: DTPlatformName appletvos).
  - IPA_ROW is one row (kind, size, state, DELETE). IPAS_PAGE is built from FILES_PAGE by string swaps, and the import
    asserts that each swap applies, so the two pages cannot drift apart silently.
  - Routes: GET /admin/apps shows the page, POST /admin/apps uploads (json=1 for the background upload), and
    POST /admin/apps/delete removes the IPA and its signed copy.
  - An upload with the file name of an App Sources app, or a file that isn't an IPA, is refused. The same name replaces.
  - The spec review found that a failed signing stayed "Signing…" forever. sign_uploads() (the upload's background
    signing) now keeps the last SignFailed text, and the IPA's row on Your IPAs shows it (e.g. "Couldn't sign Bulb:
    zsign exited with 2") until a later signing succeeds. Tested.
- The Apps group on Manage has a row named **Your IPAs** (the name the README already used for them) with a count.
  It sits between App Sources and Files for Friends.
- test_app.py, F43 block at the end of the f40 boot, after the F42 block:
  - the Apps group counts a hand-dropped IPA;
  - the upload, the listing, the refused names and the delete.
- README.md: the two places that said "drop them in data/apps/" now name Manage → Your IPAs first.

## Decisions

- The Manage list shows only IPAs without an App Sources .version marker. A source's IPA would come back on the next
  sync, so listing it here would let the admin delete something that returns.
- Delete holds the signing lock. Without it, a resign that was already running could write the signed copy back after
  the delete.
- The brief's "Apps section on Manage" is the existing Apps group. The row is named "Your IPAs", as the README already
  calls them.

## Tried that failed

None.

## Not verified

- Not seen on a real iPhone or in Safari. The upload JS is F13's, unchanged apart from the URL.
- Real zsign signing was not run; the tests stub it.
- Files over the server's upload size limit were not tried.
- The form post without JavaScript, with several files where one is refused, stops at the refused one: files before it
  are saved and signed, files after it are skipped, and the page shows only the error. The page's own upload sends one
  file per request, so this only affects browsers without JavaScript.
