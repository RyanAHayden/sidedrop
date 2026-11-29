# F46: INSTALL when the Apple TV already has the app

Status: done in code and tests. Not run against a real Apple TV with the App Store app installed.

## The problem

INSTALL on the Apps tab failed with pymobiledevice3's raw, cut-off exception when the Apple TV already had an app with the same bundle ID, signed by someone else. Most often that is the App Store app. MuTube keeps YouTube's bundle ID, so the first INSTALL of YouTube 4.54.01 on r/office/tv (2026-11-28) failed against the App Store YouTube. installd refuses the upgrade with MismatchedApplicationIdentifierEntitlement.

## What was done

- tvinstall.py: `failure(lines, name, app="this app")` takes the app name and checks for MismatchedApplicationIdentifierEntitlement first. It returns "`<TV name>` already has `<app>` from the App Store or another signer. Delete it on the Apple TV, then INSTALL again." `Install.read` passes `self.app`.
- app.py: no change. The message comes through the existing error field.
- test_app.py: feeds failure() a traceback ending in the cut-off "AppInstallError: MismatchedApplicationIdentifierEntitlement: ... rejecting upgr" line, and checks the exact plain message.
- docs/apple-tv.md, "When it doesn't work": a bullet for this message, saying the App Store app is the usual cause and to delete it on the Apple TV, then press INSTALL again.

## Tests

- test_app.py, the new failure() case, in the same run as the F44b tests.

## Tried that failed

Nothing.

## Not verified

- The exact exception text from the 2026-11-28 failure was not kept. The test's text is modelled on installd's message as quoted in journal/2026-11-19-f19-arctic-signing. The match is on the error name only, so the wording around it does not matter.
- Not run against a real Apple TV with the App Store YouTube installed. That needs deleting and reinstalling apps on r/office/tv by hand. The mapping is pure text matching, covered by the unit test.
