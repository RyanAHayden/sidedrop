# B41 Register a new iPhone restored from the old one's backup

A new iPhone restored from the old one's backup carried the old signed device cookie, so the Apps tab treated it as
the old registered iPhone: no Register prompt, and OTA installs failed. Now the page drops the device cookie when the
screen does not fit the iPhone model, and a "Register this as a new iPhone" button is on the Apps tab (under the app
list) and in the Settings tab (under the status group).

## What I did
- Reproduced first: test_app.py block after the F15 version-line checks (~line 157). A client holding 00008130-AAAA's
  valid device cookie with a screen cookie of an iPhone SE (375x667x2). On main it failed at the setup-tile assertion
  (before.txt): the page showed the Registered tile and INSTALL links.
- app.py: `SCREENS` table (PRODUCT -> CSS width, height, devicePixelRatio) and `other_phone(udid, screen)` next to
  `device_model`. The enrolled home page JS writes a `screen` cookie "WxHxDPR" and reloads once when it is new or
  changed (only if the cookie stuck, so no loop). `home()` treats a token whose screen does not fit its PRODUCT as not
  enrolled and deletes the device cookie. Display Zoom keeps aspect ratio and pixel ratio but shrinks the CSS size, so
  only a different DPR (>0.05) or aspect ratio (>3%) counts. An unknown PRODUCT or an unreadable screen never counts.
  This also covers `?enrolled=` tokens (a Home Screen icon saved there and restored from backup).
- `POST /new-iphone`: signed in only (otherwise redirect to /). Deletes the device cookie and 303s to SETUP_LINK
  (`/?go=setup`, which opens setup at step 1). The button is a jinja global `new_iphone`; it shows only when the page
  thinks the phone is registered.
- Markup name was not imported in app.py at that point, so a local `from markupsafe import Markup as _Markup` is used.
- test_app.py: matching screen shows apps; Display Zoom screen (375x812x3) still matches; SE screen shows setup and
  drops the cookie; the button appears twice (Apps and Settings); POST /new-iphone signed out redirects, signed in
  303s to `/?go=setup` and drops the cookie, and the next page shows setup open.
- Gate passes (after.txt ends "ok" on the rerun).
- Screenshots after-apps.png and after-settings.png: rendered at 390px in headless chromium, no overflow.
- Spec review fixes: the page sends its screen on every load, not only when registered, and reloads once when the cookie
  was just dropped. Before, a stale screen cookie from the backup could throw away a new registration's `?enrolled=`
  every time. The button also shows while the phone is waiting for Apple, where the setup has no Register form. The review
  also said the check uses only shape and pixel ratio, not size. That is on purpose: Display Zoom changes the size (see Limits).

## Tried and failed
- First gate run failed at test_app.py ~line 2092 (Apple TV pairing PIN answer state), unrelated to B41. It passed on
  rerun. Filed as T3 (critical) for the flaky test.

## Limits
- A same-shape upgrade (e.g. iPhone X to iPhone 15 with Display Zoom: both 375x812@3) cannot be told apart by screen;
  the button covers it.
- Every registered phone reloads once after this ships (first screen report).

## Not verified
- A real iPhone restored from a backup: no spare device or backup restore here, and the iPhone 7 test phone cannot be
  restored from another phone's backup without wiping it.
- The SCREENS values for iPhone18,x models come from memory, not checked against a device. A wrong entry only matters
  if its DPR or shape differs.
- That iOS Safari and the Home Screen app keep the `screen` cookie set from JS with `secure`. Checked only in headless
  chromium, not on iOS.

Next: if a same-shape upgrade keeps confusing people, compare against the UDID's Apple device model from App Store
Connect, or ask on first open of a long-unseen cookie.
