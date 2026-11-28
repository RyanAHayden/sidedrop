# TODO — open tasks, in order

### Next

- [ ] **D7** docs/apple-tv.md for distributors and friends: how Apple TV differs from iPhone, pairing, finding the UDID, installing from a Mac or without one (per the spike), limits; link it from the README, Limits and docs/configuration.md. More advanced than the iPhone walkthrough, no screenshots needed. | files: docs/apple-tv.md, README.md, docs/configuration.md | after: F42 — F37 journal (journal/2026-11-28-f37-apple-tv-spike) has the pairing, UDID and install steps, Mac and Mac-free.
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
- [ ] **B32** (follow-up, low) fetch_devices asks Apple for one page (limit 200, no paging): an account with more than 200 devices (iPhones plus Apple TVs, turned-off ones included) gets a short list, so Manage's iPhones and Apple TVs lists and the Apple TV slot check miscount. Follow links.next. Check: a fake asc with two pages in test_app.py. | files: app.py, test_app.py
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
