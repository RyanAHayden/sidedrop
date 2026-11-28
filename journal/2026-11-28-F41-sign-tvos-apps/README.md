# F41: Sign tvOS apps

Status: done. `sign_ipa` (app.py) signs an app whose Info.plist DTPlatformName is `appletvos` with the tvOS profile
(TV_PROFILE) and its entitlements, skips the iOS-only group fix for it, and every other app is signed as before, with PROFILE.

## Why

F39 (journal/2026-11-28-F39-tvos-profile) made the tvOS ad hoc profile, but nothing signed with it. An Apple TV app was signed
with the iOS profile, which holds no Apple TV, so it could not be installed on one.

## What was done

- New `is_tvos_ipa(path)` reads the `.app`'s Info.plist and checks DTPlatformName == "appletvos". A missing value, another value,
  or an unreadable IPA counts as iOS.
- New `signing_profile(src)` returns TV_PROFILE for a tvOS app and PROFILE otherwise.
- `app_entitlements(bid, profile=None)` reads the profile it is given, PROFILE when none is given.
- `sign_ipa`:
  - uses the app's profile for `zsign -m` and for the entitlements;
  - never builds a group fix plan for a tvOS app, since the dylib is built for iOS only;
  - raises SignFailed "Couldn't sign X: it is an Apple TV app, and no Apple TV is registered" when the tvOS profile is missing.
- `resign()` uses the app's own profile as its staleness dependency. It skips an app whose profile is missing.

## Decision

`resign()` skips an app whose profile is missing. The brief named only `sign_ipa`, but without the skip, the refusal from
`sign_ipa` would stop `resign()` at the first Apple TV app and leave every app after it unsigned. So one Apple TV app with no
Apple TV registered does not block the iPhone apps.

## Tests

At the end of test_app.py, a fresh boot:

- platform detection (tvOS, iOS, missing value, unreadable IPA);
- the refusal when no tvOS profile exists;
- `resign` skips the tvOS app, then signs it with `-m TV_PROFILE`, the tvOS entitlements and no `-l`;
- the iOS app is signed with PROFILE and `-l`;
- touching the tvOS profile re-signs only the tvOS app.

## Tried that failed

none

## Not verified

- No real tvOS IPA was signed with zsign and installed on an Apple TV. There is no Apple TV here, and zsign is stubbed in the tests.
- Whether zsign's `--rm_watch` or other flags behave correctly for tvOS bundles.
- An Apple TV app signed before F41 (with the iOS profile) keeps that copy while no Apple TV is registered: resign skips it
  and does not delete the old copy. Not tested with a live server.

## Review

The spec review found two problems, both fixed: an Apple TV app already signed with the iOS profile would not be signed again
until the tvOS profile changed, so SIGNER_VERSION is now 3 and every copy is signed again once; and the "Apple TV app" refusal
was checked for iOS apps too, so it now applies only to tvOS apps.
