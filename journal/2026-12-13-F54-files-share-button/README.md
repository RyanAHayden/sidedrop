# F54: Files tab SHARE button

Done in a control session (agent-runner take), at the user's request "do it here and now and get it deployed".

- Each Files row gets a grey `.get` SHARE button after DOWNLOAD, carrying the same signed `/f/<name>` link (`fdl(f)`, no sign-in, LINK_TTL).
- `fileShare()`: `navigator.share` (iOS share sheet) where present; else `clipboard.writeText`; else textarea + `execCommand("copy")`; if all fail, `prompt()` shows the link to copy by hand. Button reads COPIED for 2 s.
- Not reused: `lnkCopy`/`lnkShare` live in the admin Invite page only, not the home page.
- test_app.py: row regex updated; the SHARE link downloads with no session, a tampered `s` gives 403.

**Not verified**: the look of two buttons in one row on an iPhone, and the share sheet itself (needs a real iPhone); the user is checking it live after deploy.
