# TODO — open tasks, in order

### Next

- [ ] **F44** Install on Apple TV with one tap, no commands (split into F44a, F44b) | files: app.py, test_app.py, compose.yaml, Dockerfile, requirements.txt, README.md, journal/
### Follow-ups

- [ ] **F44b1** (follow-up, normal) Check INSTALL from the live Apps tab: once the live app is on host networking and the office Apple TV is paired with the server (T2), press INSTALL on an Apple TV app for r/office/tv, watch Finding/Connecting/Installing N%/Installed, then confirm with pymobiledevice3 apps query --remotepairing <bundle id> and uninstall. F44b checked the install child for real on the NAS (journal/2026-11-28-F44b-install-on-apple-tv) but not the page end to end. | files: journal/2026-11-28-F44b-install-on-apple-tv/README.md | after: T2
- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
- [ ] **F45** (follow-up, low) Settings > Apple TV (the page that registers an Apple TV's UDID) gives an admin no way to Pair Apple TV: the person looked there first for Find and found nothing, as the Pair page is only under Admin Settings > Manage > Apple TVs. For an admin, add a row on that page that opens /admin/apple-tvs/pair; friends see no change. Check: as admin the row shows and opens the Pair page; as a friend it doesn't. | files: app.py, test_app.py
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
