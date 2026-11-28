# D8: Apple TV install docs

Status: done. Docs only; no code changed.

## What was done

- docs/apple-tv.md, "Install apps" rewritten for F44b's Apps tab: INSTALL for a paired Apple TV (Manage → Apple TVs →
  Pair Apple TV first, admin only), and DOWNLOAD IPA with the pymobiledevice3 and devicectl commands typed by hand for an
  Apple TV the server can't reach. The COPY commands are gone from the text.
- Two stale lines were fixed, because they became false with the new section: "How it differs from iPhone" (the server
  can install too) and "Limits" (re-installs with INSTALL or from a computer).
- The refused-pairing line is in the install section ("Install from the server").
- "What has been tried" and "When it doesn't work" were left as on main. They say nothing about INSTALL yet; the
  additions (the NAS install step, the three "Not tried" items, and the troubleshooting rows) were filed as follow-up
  D9 (after D8), not written here.
- The install section now says finding the UDID still needs a computer (Linux, Windows or Mac).
- Nothing else on the page changed.

## Earlier failures

Nothing was run in this task, so nothing failed here. The NAS install in F44b failed twice before it worked (the noexec
/tmp, then a refused pair-verify until host_identifier was set). The refused-pairing line on the page covers the second.

**Not verified**

- The doc was checked against the code and the F44a and F44b journals only.
- No page was viewed in a browser.
- No command or INSTALL was run against an Apple TV in this task.
