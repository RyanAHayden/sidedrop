# TODO — open tasks, in order

### Next

- [ ] **F46** Apps tab > Apple TV > INSTALL: when the install fails with MismatchedApplicationIdentifierEntitlement (the Apple TV already has an app with this bundle ID from another signer, most often the App Store app: MuTube keeps YouTube's bundle ID, so on 2026-11-28 the first INSTALL of YouTube 4.54.01 on r/office/tv failed against the App Store YouTube), show '<TV name> already has <app> from the App Store or another signer. Delete it on the Apple TV, then INSTALL again.' instead of pymobiledevice3's raw, cut-off exception. Add the case to docs/apple-tv.md troubleshooting. Check: a unit test feeding tvinstall's error mapping that exception text gets the plain message. | files: tvinstall.py, app.py, test_app.py, docs/apple-tv.md
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
