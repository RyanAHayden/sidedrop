# D11: Apple TV section in the README

Status: done.

## What was done

- README.md, Contents: a new "Apple TV" entry after "What the admin can do".
- README.md, "What it is", the iFizBox bullet: once iOS is installing iFizBox, the Apps tab's iFizBox card says OPEN and the iFizBox page's button says Open iFizBox, and both open iFizBox; reloading the page brings INSTALL back.
- README.md, "What the admin can do": the Apple TV sentences are gone. The paragraph is rewrapped, keeps the iFizBox and Manage sentences, and ends with a pointer to the new section.
- README.md, new "## Apple TV" section (between "What the admin can do" and "Configuration"): what it is (same certificate, UDID typed in by hand, no iFizBox), Pair Apple TV, INSTALL, Manage Apple TVs, friends through Settings → Apple TV and DOWNLOAD IPA, and the 100-per-membership-year limit, with a link to docs/apple-tv.md.
- README.md, Limits, the 100 Apple TVs bullet: now the limit, the turned-off note ("keeps its slot until the membership renews"), and a link to the section.
- docs/apple-tv.md, "Register it": the admin's Settings → Apple TV opens the Apple TV tab, instead of "the admin doesn't see that page".
- docs/apple-tv.md, "Install apps": the Apple TV section is on the Apps tab for friends and One iPhone invite guests only; the admin's Apple TV apps are on the Apple TV tab, with DOWNLOAD IPA and an INSTALL row per paired Apple TV. The section also needs an Apple TV the viewer has that is in the tvOS profile.
- docs/apple-tv.md, "Install from the server": the fallback now says "add it by its UDID under Manage Apple TVs" (the Register Apple TV form is there). A sentence on "Not checked with Apple" was added and then taken out after the spec review: the task did not ask for it.
- docs/apple-tv.md, "Get the IPA onto the computer": the first bullet no longer says the admin sees the section; the admin's DOWNLOAD IPA is on the Apple TV tab.
- docs/apple-tv.md, "When it doesn't work": the missing-section bullet is for friends and guests, with the admin's "No Apple TV apps yet" message; the missing-INSTALL bullet says INSTALL is admin only, so a friend's section has DOWNLOAD IPA and no INSTALL row.
- Headings in docs/apple-tv.md are unchanged, so the existing anchors still work.
- B35 (the PIN form hidden until pairing starts) shows only as "the PIN box appears once pairing starts" in the README.
- After the spec review, the README's Friends bullet also names DOWNLOAD IPA as the way for any Apple TV the server can't reach, and says tvOS apps are signed once at least one Apple TV is enabled.

## Checked

Read in app.py:
- Apps tab section: `tv_apps=tv_apps if my_tvs and not is_admin() else []`, so the admin never gets it; `tv_tab` is for the admin only.
- Apple TV tab: shown for admin only (`{% if is_admin %}`); the INSTALL row needs `tv_paired`; "No Apple TV apps yet. Add an IPA built for tvOS above."
- Settings → Apple TV: for the admin it is a row that goes to the Apple TV tab; for a friend it goes to /apple-tv.
- Pair Apple TV page: Find Apple TVs, the PIN box (hidden until pairing starts), Pair, the Paired list with its status, and Manage Apple TVs (on that page).
- "Not checked with Apple" (PAIRED_UNCHECKED) and its footer: "To check one that is not checked with Apple, INSTALL an app on it, or pair it again."
- my_apple_tvs(): a viewer's Apple TVs are the session's, the invite's and those under the registered iPhone, filtered to the tvOS profile; the admin gets all of them.
- iFizBox: the card (ifzc) is on the Apps page and the button (ifzb) on the iFizBox page; ifzMark sets OPEN and Open iFizBox after ifzGot; ifzOpen goes to ifizbox://; the comment says closing or reloading brings INSTALL back.

## Failed attempts

None.

## Not verified

- Nothing was tried on a real Apple TV, and nothing was tried in a browser: the page text and paths come from reading app.py and the templates, not from running them.
- GitHub rendering of the new section and its anchors (#apple-tv, and the existing ones) was not previewed.
