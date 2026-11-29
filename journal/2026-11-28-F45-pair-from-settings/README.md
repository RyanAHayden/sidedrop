# F45: Pair from Settings > Apple TV

Status: done in code and tests. Not checked on a real iPhone yet.

## The problem

Settings > Apple TV (the page /apple-tv, which registers an Apple TV by its UDID) gave an admin no way to Pair Apple TV. The person looked there first for Find (noted in the F44a journal), but the Pair page is only under Admin Settings > Manage > Apple TVs.

## What was done

app.py:
- The /apple-tv page now starts, for an admin only, with a "Pair Apple TV" row (id tvPair, shows "N paired", opens /admin/apple-tvs/pair), its footer "Pair an Apple TV with this server, so the server can install apps on it.", then a "Register Apple TV" heading above the existing form. Friends and invite guests see the page unchanged.
- Decision: the Settings tab's Apple TV row (group sTV) used to show only for friends (F40: "the admin's is Manage > Apple TVs"). An admin therefore could only reach /apple-tv by typing the address, so the new row would have been unreachable. The Apple TV row now shows for the admin too, between the status group and Admin Settings, and the admin's footer adds "Pair one with the server there too." The friend's Settings is unchanged.

test_app.py:
- The admin's Settings group order now includes sTV.
- As admin, /apple-tv has the Pair row linking to /admin/apple-tvs/pair above the form.
- As a friend, /apple-tv has no Pair row and the friend's Settings has no Pair wording.
- The Pair page itself opening for the admin was already tested (F44a).

## Tests

- test_app.py run as a script (`python test_app.py`) on Python 3.14 with requirements.txt installed in a scratch venv: exit 0, last line "ok".

## Tried that failed

Nothing.

## Not verified

- The look on a real iPhone: no screenshot was taken. The row reuses the same row markup and icon as Manage > Apple TVs' Pair Apple TV row, so it should look the same.
