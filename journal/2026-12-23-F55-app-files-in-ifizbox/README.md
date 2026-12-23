# F55 App files open in iFizBox (not possible; DOWNLOAD kept)

Goal: swap each DOWNLOAD button in an app's GET steps (`install_list`, `a.xdl` → `adl(f)`) for an iFizBox link that
fetches the file from its signed URL.

## What I did

I looked in iFizBox's source (`~/repos/iFizBox`, at 9210d481f) for a link that takes a file from a URL:

- `native/sign/Handoff.swift:100` lists the hosts the shell accepts: import, install, myipas, add, shared, package,
  account, free-id, app, renew, renew-host and the tab names.
- `web/app/incoming.js` (header comment) lists what each one does. Only three take a URL:
  `install?url=` (an IPA to sign and install), `add?url=` (a source) and
  `shared?route=sign-ipa|deb&url=` (`web/app/share.js`: an IPA or a .deb).
- No link saves any other file (an app's files are things like `GMPE01.iso`, a game disc) or hands it to the Files
  app. `shared?route=refuse` is iFizBox's own "can't take this kind" alert.

So iFizBox has no link this task could use. As the brief says, the task blocks and says so. Nothing changed in
app.py or test_app.py.

## Decision (2026-12-23)

Asked whether to file a "save a file from a URL" link for iFizBox, the person answered: **No, keep DOWNLOAD**:
the download buttons work as they do now. So the task closes with no change to app.py or test_app.py, and
nothing is filed for iFizBox.

## Not verified

- Whether a future iFizBox build adds such a link. To unblock this task, iFizBox needs a link like
  `ifizbox://file?url=<signed URL>&name=<file>` that downloads the file and offers to save it to Files.
