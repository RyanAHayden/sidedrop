# TODO — open tasks, in order

### Next

- [ ] **B37** Home Screen app status bar is not black like iFizBox's: make the status bar above the top bar opaque black in the Home Screen app (see how /home/ryha/repos/iFizBox does it; read only). Likely cause: theme() in app.py sets meta theme-color to the palette colour, and iOS 26 tints the standalone status bar with it despite apple-mobile-web-app-status-bar-style black; in standalone mode keep it black (the manifest theme_color too), Safari tab may keep the palette colour. Check: test_app.py asserts the standalone theme-color is black; screenshot on the iPhone 7 (ssh 7) or Chromium in standalone emulation, in journal/. | files: app.py, test_app.py
### Follow-ups

- [~] **F32** (follow-up, low) Register step screenshots: capture Settings' Profile Downloaded row (under the name) and the Install Profile sheet with Install top-right, on a current-iOS iPhone, as static/reg1.jpg/reg2.jpg, and show them under the register steps and Help's Register iPhone Didn't Work like sdp1-3 (R1 changed the wording only) | files: app.py, static/**, test_app.py BLOCKED: shelved: BLOCKED: send two screenshots from your iOS 26/27 iPhone — Settings with the Profile Downloaded row under your name, and the Install Profile sheet (Install top-right) — and drop them in static/ as reg1.png/reg2.png; then crop, circle and wire them in like sdp1-3 (journal/2026-11-20-f32-register-shots)
### Parked
- [ ] **F28** (follow-up, later) F26 follow-up: the concept says Stolen Device Protection is 'only under Register iPhone Didn't Work now'. F26 took it out of the first-install sheet and Settings, but the Apps tab's unregistered setup still has it as step 1 ('Set up this iPhone: 2 steps', #sdp, sdpDone). Ask the user whether that step goes too (then setup is just Register). | files: app.py, test_app.py
