# TODO — open tasks, in order

### Next

- [ ] **F49** Manage Apple TVs moves under Pair Apple TV. The Pair Apple TV page (/admin/apple-tvs/pair) gets a row 'Manage Apple TVs' that pushes a subpage holding what Manage > Apple TVs has now: the registered Apple TVs (the slots used, switches, each one's detail/Rename) and the Add Apple TV by UDID form with Where to Find the UDID. Remove the Apple TVs row from Manage and the Pair row from that list page; Back from the subpage goes to Pair Apple TV, Back from a TV's detail to the subpage. Keep old /admin/apple-tvs links working (redirect or same page). Check: test_app.py: the Pair page links the Manage Apple TVs subpage; the subpage lists registered TVs and its UDID form registers (faked asc) as before; Manage has no Apple TVs row. | files: app.py, test_app.py | after: F48
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
