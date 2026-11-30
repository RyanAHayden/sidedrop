# B38: File links did not download

## What was done

- Cause: a Files tab row had no DOWNLOAD button, and tapping it did not download. In the Home Screen app the link
  tried to open the whole file, which took ages.
- Server (app.py): /f/ and /af/ now send `Content-Type: application/octet-stream` and `Content-Disposition: attachment`,
  as /tv/ already did. send_from_directory keeps Range (206).
- Client (app.py): each Files row is a plain row (name, size) with a blue DOWNLOAD button, like the Apps rows. All four
  kinds of download link have class `xdl`, `target=_blank` and no `download` attribute. With the attribute, the Home
  Screen app read the whole file before it showed anything.
- Client script ("B38: download links", before the Files section): it catches taps on `a.xdl` only in the Home Screen
  app. On iOS 17 and later it goes to `x-safari-` plus the absolute link, which opens the Safari app. On older iOS it
  calls window.open. In a Safari tab nothing is caught, and the link opens a new page.
- The four links are the Files tab rows (/f/), an app's extra files under the Apps tab (/af/), and Apple TV DOWNLOAD IPA
  (/tv/), on the Apple TV tab and in a friend's Apple TV section on the Apps tab. Links are absolute already, because
  signed_url uses PUBLIC_URL.
- test_app.py: checks the DOWNLOAD button on Files rows, the octet-stream and attachment headers and Range 206 on all
  three routes, and the link markup for /af/ and both /tv/ places. It runs the click handler in node: standalone iOS 26
  and 17 go to `x-safari-https://...`, standalone iOS 15 goes to window.open, and a Safari tab is not caught. One old
  assert that looked for `download="Sofa.ipa"` now looks for `/tv/Sofa.ipa`. The test gate passes.

## Check

- Test gate: passes.
- iPhone 7 (iOS 15.8.8, over ssh 7): phone_server.py ran the real app with a .txt and a .pdf in the Files folder. The
  phone could not reach this machine's LAN port, so an SSH reverse tunnel (`ssh -R 8738`) carried it. The phone opened
  `http://127.0.0.1:8738/f/...` in Safari with uiopen. Safari asked "Do you want to download" for both files, not a
  preview. The prompts were dismissed, and the phone went back to the Home Screen and locked.

## Screenshots

- files-tab.png: headless Chromium with the docs/readme_shots.py demo data plus "notes v2.txt". The Files tab shows two
  rows, each with a DOWNLOAD button. files_shot.py made it.
- iphone7-txt-prompt.png: Safari's "Do you want to download "notes.txt"?" prompt (View / Download). 375x667.
- iphone7-pdf-prompt.png: Safari's "Do you want to download "guide.pdf"?" prompt (Download). 375x667.
- phone_server.py: the server the iPhone 7 check used.

## Tried

Nothing failed except the LAN port above, which the SSH reverse tunnel got around.

## Not verified

- The Home Screen app path on a real phone. x-safari-https:// needs iOS 17 or later, and the iPhone 7 runs iOS 15, so
  the phone cannot show that path. No Home Screen app of SideDrop was set up on the phone.
- The iOS 15 window.open fallback on the phone.
- The /af/ and /tv/ links on the phone. They use the same headers and the same link script as /f/, and the test checks
  that.
- Next: on an iOS 26 iPhone, open SideDrop from the Home Screen, tap DOWNLOAD on a Files row, and check that Safari
  opens with the download prompt.
