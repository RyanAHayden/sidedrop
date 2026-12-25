# B46: cookies-blocked page names Safari > Advanced

**Why obvious:** the wrong text is one string in `home()` (app.py, the B43 branch that answers `?go=setup` signed out): it said "Settings > Apps > Safari", while on iOS 27 (checked on the iOS Simulator in T6) Block All Cookies sits under Settings > Apps > Safari > Advanced. Nothing to recreate beyond the page's text.

- Added an assertion to the B43 cookies-blocked join-link test in test_app.py: the page names "Settings > Apps > Safari > Advanced".
- Before the fix (main's app.py): `test_app.py` failed on that new assertion (AssertionError, page ends "…ings &gt; Safari), then open the link again.").
- Fix: the message now reads "Turn off Block All Cookies (Settings > Apps > Safari > Advanced, or Settings > Safari on older iOS), then open the link again."
- After the fix: the whole test_app.py gate passes.

**Not verified:** the new path on a real iPhone on iOS 27 (the path comes from T6's Simulator check; no device run here).
