# F56 Invite Friends: expired links leave the list, a used link can be renamed

## What I did

- `invites_prune()` (app.py) takes an unused one-iPhone invite past its 7 days out of invites.json. It also writes a note
  under its `invite_hash` in invites-revoked.json (`{"name", "expired"}`), as B15 does for a revoked one, so
  `invite_gone_msg` still says "This invite has expired" (`INVITE_EXPIRED`) and not "turned it off". It runs when
  Invite Friends opens (GET), when a New One-iPhone Link is made, and on the page's own refresh (/admin/invites.json),
  so a link that runs out while the page is open leaves too. Used invites stay, whatever their exp.
- A used row has a RENAME button. It asks for the name with `prompt()`, the current name filled in; Cancel posts nothing. It
  posts `do=rename`. The server gives it the same name rules as `do=new` (`invite_clean_name`, now shared). It refuses a
  bad CSRF token (403, `admin_check`), a guest (403), and an unknown or unused invite (400). Used rows put RENAME and
  REVOKE under the name in halves, like the COPY/REVOKE line of an unused row (B11).
- test_app.py: an expired link is gone from the page, from invites.json and from the refresh; its link still reads expired,
  not revoked; making a new link drops expired ones too. Rename changes a used row's name (cleaned to 30 characters),
  shows "Renamed.", changes the refresh's signature, and is refused as above.

## Screenshot

invites-390.png: headless Chromium at 390px (`agent-runner shot`). A throwaway server in the session scratchpad
stubbed the admin gate and started with three invites: Kim (unused), Sam (used) and Old (expired). Old is gone.
Sam's row has RENAME and REVOKE side by side. Nothing overflows.

## Tried

Nothing failed.

## Not verified

- The RENAME prompt on a real iPhone (Safari and the Home Screen app). Headless Chromium can't tap through `prompt()`,
  and the test posts the form directly.
