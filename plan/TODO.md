# TODO — open tasks, in order

### Next

- [ ] **F47** Pairing an Apple TV also registers it with Apple: after a successful pair (tvpair.py), read the TV's UniqueDeviceID over the new pairing (lockdown) and register it like the Register Apple TV form does (register_safely, then the tvOS profile is remade and tvOS apps re-signed). Skip when already registered. Why: Matthew & Alyssa's TV (user, 2026-11-28) paired fine but INSTALL failed with ApplicationVerificationFailed 'A valid provisioning profile for this executable was not found', since only paired, not registered. Show the result on the pair page (Registered / Apple still adding it / Apple's error). Check: test_app.py test with a faked pair + asc that the UDID is registered once and not twice; tools gate passes. | files: tvpair.py, app.py, test_app.py
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
