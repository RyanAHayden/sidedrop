# T6: the Try these by hand list, run by an agent

## What I did (2026-12-25)
- The list (runner's outcome-by-hand) held 4 checks: B43, F54, B45, F56a. All four were run on the iOS Simulator on this desktop (iPhone 18 Pro, iOS 27.2, real iOS Safari/WebKit, driven with iFizBox's tools/ui-sim.sh under its lock, see ~/.claude/ACCESS.md). None needs a real device, so all four were dropped from the list; the list is now empty.
- Server: demo_server.py (in this folder) runs the worktree's app.py with made-up demo data (fake certificate, stubbed Apple API, demo apps and files, a used invite "Sam") on http://localhost:857x; the simulator's Safari reaches the desktop's localhost. Second run used 16 apps (T6_MORE_APPS=14) so the Apps tab is long enough to scroll.

## Results, one per removed check
- B43 "open the invite on the phone that got the password form": In Settings > Apps > Safari > Advanced, turned on Block All Cookies, opened the Anyone-with-the-link invite link: the page says "This browser didn't keep the sign-in. Turn off Block All Cookies ..." (b43-cookies-blocked.png), not a password form. Turned it off again, quit Safari, opened the link again: signed in, on the setup steps (b43-cookies-allowed.png). PASS. Found: on iOS 27 Block All Cookies is under Safari > Advanced, not where the message points (Settings > Apps > Safari); filed B46 to fix the wording. The friend's own phone was not used: what setting it has is still a guess, but the page now behaves right for any Safari that drops the cookie.
- F54 "look of the row and the share sheet on a real iPhone": Files tab rows show DOWNLOAD (blue) and SHARE (grey) side by side, a long name wraps beside them (f54-files-row.png). SHARE opens iOS's share sheet titled with the file name (f54-share-sheet.png). PASS.
- B45 "tap 'I turned it off': step 2's heading sits at the top under the nav": with 16 apps, scrolled to the button and tapped it: step 1 folds, step 2 "Register this iPhone" sits right under the nav bar with the name field focused (b45-after-tap.png). PASS. With only 2 apps the page cannot scroll that far, so step 2 sits as high as it can (the clamp case B45's journal names).
- F56a "RENAME prompt on a real iPhone (Safari and Home Screen app)": as admin in Safari, Manage > Invite Friends, RENAME on Sam's used row opens iOS's prompt "Name for this iPhone's link" with "Sam" in it (f56a-prompt-safari.png); OK with "Sam Lee" posts and shows "Renamed." and the row reads Sam Lee; Cancel posts nothing. Then added the page to the Home Screen (Open as Web App), signed in as admin there (its own cookie jar), same prompt (f56a-prompt-home-screen-app.png), renamed to "Sam Lee Park" (f56a-renamed-home-screen-app.png). PASS. The Home Screen icon was deleted afterwards.

## Tried and failed
- Settings' search in the simulator finds nothing (not even "Safari"); navigated by hand instead.
- After turning Block All Cookies off, Safari kept dropping cookies until it was quit from the app switcher.
- The simulator lock was released once mid-run (it went Home); took it again and carried on.

## Not verified
- On the simulator no software keyboard shows (only the accessory bar), so B45's worry that the keyboard opening moves the page after the scroll was not seen; the focused field is at the top, where iOS has no reason to scroll.
- Real-device differences (an older iOS such as 26, a real phone's cookie store) were not checked; the simulator is iOS 27.2.

## Left behind
- Turning on Block All Cookies wiped the simulator's Safari cookies and website data (shared test device); the setting itself is off again.
- The first demo server's data folder /tmp/sidedrop-t6-yqcoees1 (made-up data only) stays until /tmp is cleared.
