# B43: a link opened where cookies are blocked says so, not a password form

## What happened (2026-12-11)
The admin sent a one-iPhone invite (connor) and the "Anyone with the link" link to one iPhone (Safari 26.5.2). The proxy log
(nginx-proxy-manager, proxy-host-5) shows both links answered 302 to `/?go=setup` with the session cookie, and the next request,
the same second, came back without it: 19339 bytes gzipped (about 57 KB, the password page; signed in is about 115 KB). The same
invite opened from curl here signed in fine, and every earlier invite in the logs (Nov 20-22) landed signed in. So the server is
right and that phone drops the cookie, most likely Safari's Block All Cookies.

## What I did
- `home()`: signed out on `/?go=setup` gives a 403 page saying the browser didn't keep the sign-in and to turn off Block All
  Cookies, then open the link again. Only a link that just signed the browser in sends anyone there (the page replaces the address
  with `/`), so signed out there means the cookie was lost; a password form can't help such a browser either. Plain `/` is unchanged.
- I kept the URL as `/?go=setup` (the brief suggested `&via=link`): it already marks the case, and 20 tests check it.
- Test (test_app.py, after the made-up join link check): a client with no cookie jar follows the join link and gets the message
  and no `type=password`; it failed on main's code and passes now.

## Tried and failed
- The first test run used the main checkout's files (ran from its folder), so it passed; rerun in the worktree, it failed as it should.

## Not verified
- On the phone itself: I can't reach it. That Block All Cookies is the setting it has is a guess from the logs; the page shows for
  any browser that drops the cookie.
