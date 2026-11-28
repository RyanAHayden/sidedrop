# F40: Register Apple TV

Status: done. An Apple TV is registered by its UDID, on Manage → Apple TVs or (for friends) Settings → Apple TV, and goes
in the tvOS profile, not the iPhones' one.

## Why

F37 (journal/2026-11-28-f37-apple-tv-spike) found that tvOS can't install a profile or open Safari, so the iPhone
registration flow doesn't work for an Apple TV. F39 made the tvOS profile and F41 signed Apple TV apps with it, but
nothing put an Apple TV into the account.

## What was done

- New in app.py, an F40 section after admin_iphone:
  - `clean_udid(text)` accepts 40 hex digits in lower case, or 8-16 hex digits in upper case with the dash; spaces are dropped.
  - `register_apple_tv(udid, name, may_enable)` runs under reg_lock:
    - refuses a UDID Apple already has as another device class (no POST);
    - checks the 100 Apple TV slots;
    - POSTs /devices with platform IOS;
    - if Apple's deviceClass is not APPLE_TV, PATCHes the device to DISABLED and refuses (F37: a made-up UDID came back as IPOD);
    - a DISABLED Apple TV is turned on only for the admin (a friend is told to ask);
    - PROCESSING goes in tv-waiting.json;
    - ENABLED makes the profiles again (regen_profile, F39) and asks for a re-sign.
  - `retry_tv_waiting` retries PROCESSING Apple TVs, at most once a minute per Apple TV. It runs on the Apple TV pages and in sync_loop.
- Pages:
  - /admin/apple-tvs: the list with switches, an Add Apple TV form, and where to find the UDID;
  - /admin/apple-tv/<id>: details and Rename;
  - /apple-tv: Settings → Apple TV, for friends and guests.
- /admin/device and /admin/devices.json take kind=tv.
- The Manage menu gets an Apple TVs row with the count. Manage → iPhones and its count leave Apple TVs out.
- A new row icon, appleTV.

## Decisions

1. Settings → Apple TV shows only for non-admins. The admin's Settings keep Manage second (the F29 concept, pinned by a
   test); the admin uses Manage → Apple TVs.
2. A One iPhone invite's guest may register one Apple TV (stored on the invite as "tv"). A friend with the password has no
   limit beyond the slots, as for iPhones.
3. The friends' form uses a per-session CSRF token (tvcsrf), since friends have no admin CSRF token.
4. Manage → iPhones now lists iPhones only, since Apple TVs have their own page and count. The F37 spike note said Apple TVs
   showed there.
5. A UDID Apple registers as a non-Apple-TV device is turned off right away, so it never gets into the iOS profile. Apple
   can't delete devices, so it still uses a slot.
6. Apple counts each device family apart (100 each a membership year), so Apple TVs have their own "N of 100 Apple TV
   slots used".

## Tests

At the end of test_app.py, a fresh boot with a fake Apple:

- UDID forms;
- the admin adds a real Apple TV: profile, re-sign, list, the iPhones page leaves it out, the Manage count;
- a UDID Apple takes as an iPod touch is turned off and refused;
- an iPhone's UDID is refused with no POST;
- rename;
- switch with kind=tv;
- friend: CSRF, a turned-off TV is refused, PROCESSING → waiting → ENABLED → profile made;
- the admin turns it back on;
- a guest registers one, a second is refused;
- 100 slots full is refused.

Two older asserts changed: Settings groups now include sTV for a non-admin; the Manage menu has 9 row icons and the Friends
group lists Apple TVs.

## Tried that failed

None worth noting beyond test fixes: the list's "No Apple TVs" footer is hidden while loading; resign_all is stubbed so
the test remakes the profile by hand.

## Not verified

- No real Apple TV was registered through the new pages. There was no live server run against Apple here; Apple's answers
  are stubbed.
- The page looks were not checked on an iPhone or in a browser screenshot.
- The Apple Configurator wording (where it shows the UDID) is from Apple's docs and was not tried; F37 tried only pymobiledevice3.
- Whether Apple's 100-slot count for Apple TVs is truly separate from iPhones was not checked against the live account.
- Installing an Apple TV app on the TV from SideDrop is not part of this task.

## Review

The spec review found:

- Manage's Apple TVs row showed a bare count; it now reads "N of 100", like iPhones. Fixed.
- `fetch_devices` asks Apple for one page (limit 200) and does not follow the next page. This was already so before this task, and it can miscount with more than 200 devices. Filed as B32.
- Kept on purpose:
  - the one-Apple-TV-per-invite limit (a shared invite can't fill the account);
  - the waiting state (Apple answers PROCESSING for a new device);
  - turning a non-Apple-TV UDID off (from the F37 finding);
  - the Settings row hidden from the admin.
- Accepted:
  - The Apple TV pages ask Apple about waiting Apple TVs on load (at most once a minute each), as the home page already does for waiting iPhones (B29).
  - Two posts from the same guest at the same moment could register two Apple TVs on one invite, because the check is not held under the invites lock across Apple's calls. This was judged too unlikely to be worth the lock.
