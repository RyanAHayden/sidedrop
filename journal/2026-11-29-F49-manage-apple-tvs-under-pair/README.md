# F49: Manage Apple TVs under Pair Apple TV

## What was done

- Manage > Friends no longer has an Apple TVs row: it is iPhones, Invite Friends, Passwords.
- Pair Apple TV (/admin/apple-tvs/pair, reached from the Apple TV tab's Pair Apple TV row, F48) has a new row
  "Manage Apple TVs" under its Paired list, with "N of SLOTS" like the old Manage row. Its footer: "The Apple TVs
  registered with Apple: turn one off, rename one, or add one by its UDID." The row pushes the Manage Apple TVs page.
- Manage Apple TVs is the old Manage > Apple TVs page at the same URL, /admin/apple-tvs, retitled "Manage Apple TVs".
  It has the registered Apple TVs (slots used, on/off switches, each TV's detail with Rename), the Add Apple TV form
  (Register Apple TV by name and UDID) and Where to Find the UDID. Its Pair Apple TV row and footer were removed.
- Back links: a TV's detail goes to Manage Apple TVs; Manage Apple TVs goes to Pair Apple TV; Pair Apple TV goes to
  the Apple TV tab (/#appletv), where it used to go to Manage > Apple TVs.
- INSTALL's error texts name the new path. "Pair it again: Pair Apple TV, below." (the Pair Apple TV row is below the
  INSTALL rows on the Apple TV tab) and "Check that it is registered under Pair Apple TV › Manage Apple TVs". The
  pairing's no-UDID line says "Add it under Manage Apple TVs with its UDID."
- Docs: docs/apple-tv.md, README.md, docs/configuration.md name the new paths (see Tried and changed).

## Tried and changed

- The Apple TV tab's INSTALL rows are for the admin (F48), so the places that said "on the Apps tab" for them now say
  "on the Apple TV tab": docs/apple-tv.md (the INSTALL steps) and README.md (the Apple TV line and the Download IPA
  line). The Apps tab's Apple TV section is still the one for friends.
- docs/configuration.md's Friends row listed "Apple TVs"; Manage's Friends group no longer has it, so it is removed
  from that list.
- GLOSSARY.md's Manage entry ("The admin's pages: iPhones, Apple TVs, …") is kept: Manage Apple TVs is still one of
  the admin's pages (/admin/apple-tvs), only reached from Pair Apple TV now.

## Decisions

- The subpage keeps the URL /admin/apple-tvs rather than a new URL with a redirect. Old links and the switch's
  redirect keep working, and it is the smallest change.
- Pair Apple TV's Back goes to the Apple TV tab, since Manage no longer leads to it.
- INSTALL's error texts are updated because they named the removed path. tvinstall.py is outside the task's file list,
  so the change there is only those strings.

## Tests

test_app.py (passes): Manage's Friends group is iPhones, Invite Friends, Passwords (9 row icons, was 10) and has no /admin/apple-tvs link; the Pair page has the Manage Apple TVs
row (1 of 100) linking /admin/apple-tvs; the back links of the three pages are as above; the UDID form still registers
through the faked App Store Connect at /admin/apple-tvs (existing tests).

## Not verified

- The pages on a real phone. Chromium screenshots at iPhone size (the readme_shots demo data) show the Pair page's
  Manage Apple TVs row ("0 of 100") with Back "Apple TV", and Manage Apple TVs with Back "Pair Apple TV". They also
  showed an older bug, filed as B35: the Pair page shows its PIN form and an empty message box before pairing starts.
- The README screenshots. docs/readme_shots.py was not run, as it needs Apple's UI kit. Its "manage" shot (/admin)
  is from before this change, so a screenshot of Manage may still show an Apple TVs row until it is re-taken.
