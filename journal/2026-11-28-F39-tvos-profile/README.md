# F39: Apple TV profile

Status: done. `regen_profile()` (app.py) also writes a tvOS ad hoc profile (TVOS_APP_ADHOC, APPLE_TV devices only), and the
iOS profile no longer lists Apple TVs.

## Why

F37 (journal/2026-11-28-f37-apple-tv-spike) found that Apple registers an Apple TV as platform IOS with deviceClass APPLE_TV,
and refuses an IOS_APP_ADHOC profile that holds one (409 "Invalid deviceClass for profile type"). `regen_profile()` deleted
the old profile before posting the new one, so one enabled Apple TV left the server with no iOS profile.

## What was done

- New `make_profile(path, name, type, bundle, cert, devices)` does the delete, post and file swap. It deletes only profiles
  whose name is exactly the one asked, since the name filter could also match the other profile.
- `regen_profile()` asks Apple for the devices once and splits them with `is_apple_tv` (deviceClass == APPLE_TV).
  - The iOS profile is made from the other devices. When there are none, this step is skipped, so the old profile stays:
    Apple refuses an empty profile, and the old code raised on that.
  - The tvOS profile is then made from the Apple TVs, inside a try/except that logs "tvOS profile: …". A problem with the
    Apple TV profile never fails an iPhone registration.
  - With no Apple TV enabled, the tvOS profile is deleted at Apple and its file removed.
- New constants: `TV_PROFILE` = `DATA/tvos-adhoc.mobileprovision`, and `TV_PROFILE_NAME` (env, default "sidedrop tvos adhoc").
- `profile_catch_up` (B31) now ignores Apple TVs. Otherwise an enabled Apple TV, never in the iOS profile, would make it
  regenerate every hour.
- Docs: developer-account.md section 4 and configuration.md (generated files).

## Tests

At the end of test_app.py, a stub App Store Connect refuses the wrong deviceClass for each profile type, refuses an empty
devices list, has a loose name filter, and asserts that each DELETE removes the profile being made. Checks:

- iPhones only: no tvOS profile.
- An Apple TV added: the iOS profile holds I1 and I2, the tvOS profile holds TV1.
- Made again: each profile replaces its own.
- The Apple TV turned off: the tvOS profile is gone at Apple and on disk.
- A 503 on the tvOS POST: the iOS profile is kept.
- `profile_catch_up` with an enabled Apple TV does not make the profile again.

The gate passed.

## Left as before, on purpose

Each profile is still deleted at Apple before the new one is posted, as before F39. Apple probably refuses a second profile with
the same name (not checked), so this order was kept. If the POST fails, Apple has no profile until the next try. The local file is replaced
only after a successful POST, so the server keeps signing with the last good one. This holds for the tvOS file too.

## Tried that failed

none

## Not verified

- Against the real App Store Connect. The office Apple TV (`r/office/tv`) is DISABLED and stays so until this is live on
  the server. The check, after deploy, is to turn it on and watch the live server make both profiles.
- Whether the real `filter[name]` on /profiles matches exactly or loosely. The code handles both.
- Signing and installing tvOS apps with the new profile is not part of F39.
