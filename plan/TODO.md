# TODO — open tasks, in order

### Next

- [ ] **B39** (follow-up, high) Status bar is still coloured in a Safari tab: B37 made it black only in the Home Screen app (theme() in app.py sets theme-color to THEME_COLORS[p] when not standalone). Make it black everywhere, like iFizBox: theme-color #000 always, in the static meta tags too (the home page head and the second head near line 3768), and drop the now-unused standalone branch. Check: test_app.py asserts every theme-color is #000 with no palette colour, Safari tab and standalone. | files: app.py, test_app.py
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
