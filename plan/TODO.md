# TODO — open tasks, in order

### Next

- [ ] **F53** Next try at Merge health: answer which recommended change to queue (the run filed this; its report lists what is off) (R4): File the iFizBox research task (text in plan/merge-health.md) from an iFizBox slot | files: plan/merge-health.md | after: R4
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
- [ ] **F52** (follow-up, later) Web push 'Your iPhone is ready: open SideDrop to install apps' when a waiting iPhone (waiting.json, B29) gets into the profile (F51's waiting_loop / retry_waiting is the place). SideDrop has no web push since C2 removed it with update alerts (pywebpush, vapid.pem, push.json, /push, /sw.js, the permission prompt): this brings back push only for this message, with a subscribe prompt on the Waiting for Apple page. Ask the person first whether they want push back at all. Check: test_app.py test that a WAITING iPhone with a push.json subscription that Apple reports ENABLED is pushed once with that text (fake asc and webpush), and one with no subscription is not. | files: app.py, test_app.py, requirements.txt | after: F51
