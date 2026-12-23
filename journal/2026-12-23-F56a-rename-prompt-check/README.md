# F56a Invite Friends: the rest of F56 (checked; nothing left to build)

## What I did

- F56a was filed as "the rest of F56" after F56 landed (3b6c9de). I went through every part of F56's brief against main.
  Everything is there, so no app.py or test_app.py change.
- `invites_prune()` drops unused invites past 7 days from invites.json on page load (GET), on New One-iPhone Link
  (do=new) and on the /admin/invites.json refresh. It writes `{"name", "expired"}` under `invite_hash` in
  invites-revoked.json, so `invite_gone_msg` still returns INVITE_EXPIRED, not "turned it off".
- Used rows have a RENAME button posting `do=rename`, using `invite_clean_name` (same rules as do=new). It is refused for a
  bad CSRF token (403), a guest (403), and an unknown or unused invite (400).
- test_app.py already covers all of F56's Check.

## Checked in the browser

- A throwaway script in the session scratchpad (not kept in the repo) imported app.py with a temp DATA dir, stubbed
  is_admin/logged_in/admin_check, served it with werkzeug, and drove it with Playwright headless Chromium at 390px.
- RENAME opened a prompt "Name for this iPhone's link" with "Sam" filled in. Cancel posted nothing and the name stayed "Sam".
- Accepting "Pat <x> Lee" posted do=rename and redirected to /admin/invites?done=renamed, showing "Renamed.".
  invites.json held "Pat x Lee" (the < > stripped).
- renamed-390.png: the page after the rename. The row reads "Used by an iPhone on Dec 31, 1969" only because the fixture
  invite had no 'used' time; a real registration sets it. Not a bug.

## Tried

Nothing failed.

## Not verified

- The RENAME prompt on a real iPhone (Safari and the Home Screen app). It needs the physical phone; headless Chromium's
  prompt() was checked instead.
