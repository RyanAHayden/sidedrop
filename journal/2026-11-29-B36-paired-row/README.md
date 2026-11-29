# B36: Pair Apple TV's Paired list row was huge and cut off

## What was done

- Cause: each Paired row was `row kvr`. The shared rule `.kvr>div{flex:none!important}` keeps the name column at its
  natural width, so the long status in its `<small>` stayed on one line and ran past the right edge. The address went
  in `span.val`, which `.kvr .val` lets wrap anywhere, so a long IPv6 address became a narrow, tall column.
- Fix (app.py, PAIR_TV): a Paired row is now a plain `row` (name, then the status in `<small>`). The address is gone
  from the row. The list has the class `tvpl`, and `.tvpl small{overflow-wrap:anywhere}` makes a long status
  (an Apple error, up to 200 characters) wrap.
- PAIRED_UNCHECKED is now short: "Not checked with Apple". The how-to is PAIRED_UNCHECKED_HOW, added to the list's
  footer only when a listed Apple TV is not checked.
- test_app.py: the Pair page has no address and no `kvr` in the Paired list, and its row is `<div class=row>`. The
  unchecked status is the short text, and the how-to is in the footer while an Apple TV is unchecked and gone once
  it is Registered.

## Screenshot

pair-after.png: headless Chromium, 402x874 at 2x. A throwaway script in the session scratchpad served the app with
admin_gate, the device list and `tvpair.paired` stubbed. Two Apple TVs are paired, both with long IPv6 addresses: one
not checked, and one whose status is a long Apple error. The first row is a normal two-line row. The error wraps onto
four lines, and nothing is clipped.

## Tried

Nothing failed.

## Not verified

- Real iPhone Safari: no device was used. The change is plain flex and wrap CSS.
- A real Apple TV pairing: the screenshot uses stubbed paired data.
