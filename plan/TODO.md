# TODO — open tasks, in order

### Next

- [ ] **F43** Upload IPAs on Manage: today the admin's own IPAs only get in by dropping files into data/apps/ on the server, and the person never found that. Add an Apps section on Manage to upload .ipa files (same background per-file upload as the Files page, F13) into data/apps/, list them with delete, and sign them right away (iOS or tvOS by DTPlatformName, F41). Check: test_app.py uploads a small iOS and a small tvOS IPA, both land in data/apps/ and show on the Apps tab in the right section; delete removes the file and its signed copy. | files: app.py, test_app.py, README.md
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
