# D9: Apple TV install, tried and troubleshooting

Status: done. Docs only; no code changed.

## What was done

- D9 added to docs/apple-tv.md, in "What has been tried" and "When it doesn't work":
  - a paragraph on the 2026-11-28 install step behind INSTALL (a TrueNAS container with host networking, a small test
    app, a copied pairing record with host_identifier added; the app installed);
  - under "Not tried:", INSTALL on the live page, Pair Apple TV on a real Apple TV, and a large app;
  - three troubleshooting entries: no INSTALL row (admin only, needs a paired Apple TV, hidden while Signing…), INSTALL
    didn't find the Apple TV, and the refused-pairing message.
- Checked against journal/2026-11-28-F44a-pair-apple-tv, journal/2026-11-28-F44b-install-on-apple-tv, tvinstall.py
  (failure()) and the Apps tab template in app.py.

## Tried that failed

None. Nothing was run in this task.

## Noticed

- The "Install from the server" section still says a refused pairing "can happen when the server's hostname changes".
  Since B33, new pairing records store host_identifier, so this applies only to records without it. Filed as D10;
  not changed here.

**Not verified**

- Nothing was run on a real Apple TV or in a browser (docs-only task, unattended).
- Whether Pair Apple TV has been tried on a real Apple TV rests on the repo's records. The follow-up T2 (pairing the
  office Apple TV) is still waiting for a person.
