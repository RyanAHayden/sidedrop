# B34: old pairings said "Not registered with Apple"

## What was done

- Bug: the Pair Apple TV page's Paired list said "Not registered with Apple" for Apple TVs paired before F47
  (seen live on 2026-11-28 for r/office/tv and Matthew & Alyssa's TV, both ENABLED at Apple and in the tvOS
  profile). Their tv-paired.json entry has no `udid`, so paired_tv_status fell back to that line.
- app.py, paired_tv_status: for an entry with no `udid`, it shows the reg words a pairing kept, else the new
  PAIRED_UNCHECKED line: "Not checked with Apple yet: INSTALL an app on it, or pair it again, to check".
  An entry with a `udid` is unchanged, so it can still say "Not registered with Apple", which is true for it.
- tvinstall.py: the install child prints `UDID <udid>` (rsd.udid from the RemoteXPC handshake) right after the
  tunnel opens, before `STEP sending`. The parent's Install.read passes it to the new
  tvpair.learn_udid(data, identifier, udid), which writes it into the tv-paired.json entry when the entry has no
  UDID or a different one. So the next INSTALL on an old pairing makes its status exact.
- An INSTALL that learns the UDID doesn't register the Apple TV with Apple (not asked); the list then says where it
  is at Apple.
- Not connecting to the Apple TV when the Pair page opens: that would take seconds of Bonjour and a tunnel per
  TV on every page load.

## Tried and changed

- The first test assumed r/office/tv's entry in the suite had no `udid` key. The suite's pairing (F47 code) stores
  `udid: null` and a reg, so that entry was not an old one. The test now writes a true pre-F47 entry.
- A first version also said "Registered" for an old entry when Apple's saved list had an Apple TV of the same name
  in the tvOS profile. The spec review flagged it as not asked, and wrong for two Apple TVs of one name: removed.

## Tests

test_app.py, after the F44b install tests: r/office/tv's entry is stripped of `udid` and reg (as before F47). The Pair page
shows the PAIRED_UNCHECKED line for r/office/tv and no "Not registered with Apple". A fake install child that prints
a UDID stores it, and the page then says Registered. learn_udid returns False for an unknown identifier or an
unchanged UDID.

## Not verified

- That a real Apple TV's rsd.udid is set during INSTALL's tunnel. F47's read_udid uses rsd.udid or lockdown's
  UniqueDeviceID; INSTALL only uses rsd.udid so it adds no extra request. No Apple TV was reachable from this
  session.
- The live Pair page for r/office/tv and Matthew & Alyssa's TV: the live server isn't reachable from here. Until an
  INSTALL on each, they show the "Not checked" line, not "Registered".
