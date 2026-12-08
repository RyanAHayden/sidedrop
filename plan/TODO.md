# TODO — open tasks, in order

### Next

- [ ] **F51** Waiting iPhones (waiting.json, B29) are only re-checked with Apple when a page loads (retry_waiting), and profile_catch_up runs only on page loads too, so a phone Apple has finished adding sits unnoticed until someone opens the site. Add a background thread that runs retry_waiting() every 5 minutes while WAITING is not empty, and when an iPhone leaves WAITING because it made the profile, send it a web push (push.json) 'Your iPhone is ready: open SideDrop to install apps' if it has a subscription. Check: test_app.py test that a WAITING iPhone that Apple reports ENABLED is regenerated into the profile and pushed without any page load (fake asc and push). | files: app.py, test_app.py
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
