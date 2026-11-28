# B32 Device list stops at 200 devices

An account with more than 200 devices got a short list, because `fetch_devices` asked App Store Connect for one page of
`/devices` and never followed the next link.

## What I did

- `app.py`: `ASC_BASE` and `asc_all(path, params)` sit beside `fetch_devices`. `asc_all` gets the first page with the
  params, then follows `links.next` (a full URL that already carries cursor, limit and filters) by stripping `ASC_BASE` and
  calling `asc("GET", rest)` with no params, until there is no next link. A guard stops after 100 more pages (20,000 rows),
  and a next link not under `ASC_BASE` is ignored. `fetch_devices` now uses `asc_all`.
- `test_app.py`: B32 block at the end with a fake `asc` that serves 250 devices in two pages (200 + 50, every other one an
  Apple TV). It checks that `fetch_devices` returns all 250 in order in two calls, that the second call has no params, that
  the saved list has 250, and that `tv_rows` counts 125.

## Tried and failed

Nothing.

## Not verified

- The real App Store Connect API: no account here has more than 200 devices, and the test must not call Apple. The shape
  of `links.next` comes from Apple's documented paging (an absolute URL under `https://api.appstoreconnect.apple.com/v1`),
  not from a live response.
- Manage's iPhones and Apple TVs lists and the 100 Apple TV slot check were not checked on a live account with more than
  200 devices.
