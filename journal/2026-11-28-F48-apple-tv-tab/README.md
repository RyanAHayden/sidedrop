# F48: Apple TV tab for admins

## What was done

- app.py, the main page (GET /): a new `t-appletv` section, rendered only for the admin, and an Apple TV tab
  (`href=#appletv`, a TV glyph) in the tab bar before Settings. Tabs: Apps, iFizBox, Files (when there are files),
  Apple TV, Settings: 5 at most; `.tabs` is already `grid-auto-columns:1fr`, so a 5th column needs no CSS change
  (comment updated).
- The tab, in order: Add IPA (`#tvup`: a one-file form posting to `/admin/apps`, the Manage > Your IPAs upload, with
  json=1 by XHR and a progress label; the page reloads 1.5 s after the IPA is saved; GET / signs stale IPAs
  before it renders (unless a registration's re-sign is running), so the app is usually listed on that reload; if
  not, it shows on the next Reload; without JS the form posts and lands on Your IPAs), then Apple TV Apps (every signed tvOS IPA, DOWNLOAD IPA
  kept, and F44b's INSTALL row per paired Apple TV with its poll script, moved here as is), then the Pair Apple TV
  row (`#tvPairTab`, "N paired", pushes /admin/apple-tvs/pair).
- The Apps tab's Apple TV section (`#tvapps`) is now only for friends and invite guests: Download IPA and the
  "computer paired with your Apple TV" footer. The admin no longer gets it.
- Settings > Apple TV: the admin's row opens the Apple TV tab (`go('appletv')`); a friend's still pushes /apple-tv.
- `tv_paired` is read for the admin on every load (a small JSON file), for the INSTALL rows and the paired count.

## Tried and changed

- A friend check placed after the F42 test turned the friend's Apple TV off had no DOWNLOAD IPA any more; the
  friend checks went to the F42 block, where both friends have one.

## Decisions

- The admin's Settings > Apple TV row now goes to the tab, as the brief says, so the admin's /apple-tv page is no
  longer linked from Settings. The admin registers an Apple TV by its UDID under Manage > Apple TVs (same form).
- Kept small texts the tab needs: an empty state with no Apple TV apps, a footer when nothing is paired, and the
  Pair row's footer (as on F45's page).

## Spec review

Fixed a stray whitespace change and made the tab bar test check the grid rule and count the 5 tabs, not a comment.
Its other notes (extra footers, the noscript button, Settings' row no longer reaching /apple-tv) are kept on purpose,
see Decisions.

## Tests

test_app.py: the admin's tabs (with Files) are apps, ifizbox, files, appletv, settings; a friend's have no
appletv and no `t-appletv`; the admin's Apple TV tab has Add IPA, then the apps, then Pair Apple TV, and the Apps tab
has no `#tvapps`; with a paired TV the INSTALL rows are in the tab and none before it; friends keep Download IPA and
Settings' /apple-tv row; the admin's Settings row goes to `#appletv`.

## Not verified

- How the 5-tab bar and the new tab look on a phone (label widths at 320pt, the TV glyph): no screenshot was taken,
  this run has no phone and the check is by eye. The layout is the same grid as the 4-tab bar.
- The Add IPA upload by XHR in a real browser: the test covers the POST /admin/apps it uses (F43), not the script.
