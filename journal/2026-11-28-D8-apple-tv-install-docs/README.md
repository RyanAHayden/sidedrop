# D8: Apple TV install docs

Status: done. Docs only; no code changed.

## What was done

- docs/apple-tv.md, "Install apps" rewritten for F44b's Apps tab: INSTALL for a paired Apple TV (Manage → Apple TVs →
  Pair Apple TV first, admin only), and DOWNLOAD IPA with the pymobiledevice3 and devicectl commands typed by hand for an
  Apple TV the server can't reach. The COPY commands are gone from the text.
- The other stale lines on the page were fixed too, because they contradicted the new section: "How it differs from
  iPhone" (the server can install too), "Limits" (re-installs with INSTALL or from a computer), "What has been tried" and
  "Not tried" (the NAS install step; INSTALL on the live page, Pair Apple TV on a real TV and a large app not tried), and
  "When it doesn't work" (no INSTALL row, server doesn't find the TV, refused pairing).
- Nothing else on the page changed.

## Earlier failures

Nothing was run in this task, so nothing failed here. The NAS install in F44b failed twice before it worked (the noexec
/tmp, then a refused pair-verify until host_identifier was set). The refused-pairing line on the page covers the second.

**Not verified**

- The doc was checked against the code and the F44a and F44b journals only.
- No page was viewed in a browser.
- No command or INSTALL was run against an Apple TV in this task.
