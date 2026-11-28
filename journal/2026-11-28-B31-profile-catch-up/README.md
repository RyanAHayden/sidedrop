# B31 Profile misses ENABLED iPhones not in the waiting file

Abram's iPhone17,3 went PROCESSING under B28 code (before WAITING existed), so `retry_waiting()` never looked at it, and
the profile stayed without it after Apple enabled it.

## What I did

- `app.py`: `profile_catch_up()` lists the ENABLED iOS devices at Apple; when one is missing from the profile it runs
  `regen_profile()` under `reg_lock`, and `resign_later()` when the new profile gained a device. It asks Apple at most once an
  hour (`profile_checked`), does nothing before a profile exists (setup not done), and logs failures instead of raising.
- Called from `sync_loop()` (hourly, after the resign) and from `/check` (page load), beside `retry_waiting()`. `sync_loop`
  only runs when SOURCES is set, so `/check` covers a server without sources.
- `test_app.py`: B31 block with `asc` mocked: no regen while the profile is complete, none inside the hour, and via `/check` an
  ENABLED device absent from both the profile and WAITING gets the profile remade and signing asked.

## Tried and failed

Nothing.

## Not verified

- The live server: Abram's iPhone lands in the profile only after this is deployed and someone loads a page (or the hour
  loop runs); I have no access to check the deployed profile from here.
