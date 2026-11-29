# F50: OPEN iFizBox once it is installing

## What was done

- app.py, the main page's JS: a page variable `ifzGot` (0 on every load). When ifzRun's install poll reaches stage 2
  ("iOS is installing iFizBox…"), it is set and `ifzMark()` relabels the buttons:
  - Home's iFizBox card (`#ifzc`, new id, plus `data-title`): **OPEN**, aria-label "Open iFizBox".
  - The iFizBox page's button (`#ifzb`): **Open iFizBox**.
- Tapping either then opens `ifizbox://` (`ifzOpen`), the scheme the import link already uses: `ifzGo` and `ifzRun`
  return `ifzOpen()` first while `ifzGot` is set, so no new install starts.
- refreshIn's swap of t-apps and t-ifizbox calls `ifzMark()` after it, so the label stays.
- Nothing is stored: no localStorage, sessionStorage, cookie or server state. Closing or reloading the page brings
  INSTALL back.

## Tried and changed

- The brief's wording was "OPEN iFizBox" on both. On the card, at iPhone width (402 pt), "OPEN iFizBox" overflowed
  the row and was cut off at the right edge (seen in the screenshot). The card shows the name right beside its
  button, so it says OPEN (aria-label "Open iFizBox"). The page's wide button says "Open iFizBox", in the case its
  "Install iFizBox" uses.
- A scratch Playwright run first reported two opens for one card tap: Playwright's `evaluate` called the arrow
  function the script assigned. A stack trace showed the tap itself opens once.

## Tests

test_app.py: the card's markup (id=ifzc, data-title); `let ifzGot=0;`; `ifzOpen` sets `ifizbox://`; stage 2 sets
the flag and marks; ifzRun and ifzGo open instead of installing once it is set; the two labels; refreshIn's swap
is followed by `ifzMark();`; `ifzGot` appears only those 5 times and never beside localStorage, sessionStorage,
cookie or fetch.

Screenshots (Chromium at iPhone size, readme_shots demo data, `/install/<token>` faked to answer started):
cards.png is the card before, after the faked install, and after a reload (INSTALL again); pages.png is the
iFizBox page before and after. The same run checked: the page button says "Open iFizBox" after the install,
both labels survive refreshIn(), a card tap calls ifzOpen and stays on Apps, and a reload gives INSTALL and
Install iFizBox again.

## Not verified

- That `ifizbox://` opens iFizBox on a real iPhone from Safari and from the Home Screen app. There's no iPhone
  here; the import link already uses this scheme on phones.
- A real install's stage 2 on a phone: the server's /install/<token> answer was faked in Chromium.
