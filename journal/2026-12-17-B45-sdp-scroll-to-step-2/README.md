# B45 Setup step 1: 'I turned it off' scrolls to step 2

## What I did
- Reproduced in headless Chromium (Playwright, `/usr/bin/chromium`) at 390×844, mobile and touch, with `repro.py` (in this folder; run it as
  `uv run --no-project --with-requirements requirements.txt --with playwright python -u repro.py <repo> <png>`). It renders the setup page
  from the app (setup link `?password=`, 10 signed apps listed below the steps so the page is as long as a real one), taps 'I turned it off'
  and reads where step 2 (`#reg`) is.
- **Before (main):** `after tap: #scr.scrollTop 75 #reg top 334 max 655` → STEP 2 NOT AT TOP. The fold of step 1 shrinks the page and
  `focus()` only scrolls the name field into view, so step 2's heading is left mid-screen and lower, not under the nav.
- Fix in `app.py` `sdpDone(save)`: focus the name field with `{preventScroll:true}`, then `goTo(reg)` (the #scr scroller helper; not
  scrollIntoView, see the #scr comment).
- **After (branch):** `after tap: #scr.scrollTop 353 #reg top 56 max 655` → STEP 2 AT TOP (56px = right under the nav, goTo's offset).
- Test in `test_app.py` (after the F30 setup-link checks): the page's `sdpDone` calls `goTo(reg)` and focuses with `preventScroll:true`.
  The same check on main's `app.py`: FAIL; on this branch: PASS.

## Tried that failed
- First repro had no apps listed: the page was too short for any scroll to put step 2 at the top (max scroll 37px). Added signed apps.
- Playwright's `page.screenshot` hangs in this setup (fonts?), so the captures are the measured positions, not pictures.

## Not verified
- On a real iPhone in Safari: the keyboard opening on focus may move the visual viewport after goTo. iOS 15+ honours `preventScroll`.
  No iPhone is reachable from this runner for the setup page; needs a person to tap 'I turned it off' on a phone.
- A very short Apps list: if the page cannot scroll that far, goTo stops at the bottom (Math.min clamp), and step 2 sits as high as it can.
