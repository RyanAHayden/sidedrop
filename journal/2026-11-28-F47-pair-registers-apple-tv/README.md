# F47: Pairing an Apple TV also registers it with Apple

Status: done in code and tests. Not run against a real Apple TV: the pairing needs a person at the TV.

## The problem

Matthew & Alyssa's Apple TV (2026-11-28) paired fine, but INSTALL then failed with ApplicationVerificationFailed,
"A valid provisioning profile for this executable was not found". The pairing only connected the Apple TV to the
server. It was not registered with Apple, so its UDID was not in the tvOS profile.

## What was done

- tvpair.py: after a successful pair, the pairing child (`pair_child` -> `read_udid`) finds the Apple TV on
  `_remotepairing._tcp` the way INSTALL does (`tvinstall.find_remotepairing`, matched by authTag). It opens
  pymobiledevice3's userspace tunnel and reads the UDID from the RSD handshake (`rsd.udid`, else lockdown
  `get_value` UniqueDeviceID). It prints `UDID <udid>` or `NOUDID <why>`, with a 90 s limit.
- tvpair.py, `Pairing.finish`: calls `tvpair.register`, which app.py sets to `register_paired_tv`. An Apple TV that
  is already in the tvOS profile gets "Registered with Apple already." and no call to Apple. Otherwise it calls
  `register_apple_tv(udid, name, may_enable=True)`, the same as the Register Apple TV form: POST /devices, the tvOS
  profile is remade, and the apps are re-signed.
- New pair state `registering`, between PIN and paired.
- tv-paired.json keeps `udid` and `reg` ({state, words}). A later pairing whose UDID read fails reuses the kept UDID.
- Pair page: "Paired with X. Registering it with Apple…", then the result: Registered, Apple still adding it, or
  Apple's error. On an error the page doesn't reload, so the message stays visible.
- Paired list: each Apple TV's status is shown live: Registered / Apple is still adding it / the error /
  Not registered with Apple.
- The brief said `register_safely`, which is the iPhones' path. The Register Apple TV form uses `register_apple_tv`,
  so that is what is used.

## Tests

- test_app.py, F47 block. A fake pair child prints PAIRED, then UDID or NOUDID.
  - NOUDID: paired but not registered, and no Apple call.
  - UDID: one POST /devices, the Apple TV is in the tvOS profile, one resign.
  - Pairing again: no Apple call.
  - NOUDID after a pairing with a UDID: the kept UDID is reused.
  - PROCESSING: waiting.
  - Apple error: failed, with Apple's text.
- Gate: passes.

## Tried that failed

- The first test run failed because an earlier test fills all 100 Apple TV slots. The new test raises `X.SLOTS` to
  200 for its block and puts it back.
- The second failed on the Paired list: the child prints the UDID as the TV gives it, Apple's records hold it cleaned
  (`clean_udid`), so the list now cleans it before looking it up.

## Not verified

- The real UDID read against an Apple TV (`read_udid`). Pairing needs someone to put the TV on Remote App and Devices
  and type the PIN shown on screen. No one is at this unattended run. The pymobiledevice3 calls are the ones INSTALL
  used live in F44b1 (same find, same tunnel), plus `rsd.udid`, which pymobiledevice3 11.66.1 sets from the
  handshake's Properties.UniqueDeviceID.
- The Pair page's new messages in a browser. The JS was only checked by string in the test.
