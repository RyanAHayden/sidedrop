# D7: Apple TV docs

Status: done (docs only). The Apple TV support from F37 to F42 is written up for distributors and friends
in `docs/apple-tv.md`, and linked from the README and the configuration page.

## What was done

- `docs/apple-tv.md` (new): how an Apple TV differs from an iPhone; for the distributor (tvOS apps in `data/apps/`,
  Manage → Apple TVs, the tvOS profile linked to developer-account.md#4-iphones-and-the-profile); pairing with
  `pymobiledevice3 remote pair`; finding the UDID (`rsd-info --remotepairing`, Xcode, Apple Configurator); registering;
  installing (the Apps tab's Apple TV section, copying the signed link, `apps install --remotepairing`, `xcrun devicectl`);
  limits; what has been tried; when it doesn't work.
- `README.md`: the "Apple TVs" sentence under What the admin can do links the new page (and the paragraph is wrapped);
  a bullet for 100 Apple TVs a year, apart from iPhones, under Limits; the docs/ row of the Development table links it.
- `docs/configuration.md`: the "Apple TVs" bullet under Manage, in more detail, ends with a link to apple-tv.md.

## Facts and where they came from

- F37 journal: pairing, the UDID forms, install and launch from Linux, the failed routes, what was not tried.
- F39 to F42 code in `app.py`: the tvOS profile, the sign-on-enable behaviour, the Apple TV pages and the Apps tab section
  (who sees it, the DOWNLOAD IPA button, the two commands, the 7-day signed link via `LINK_TTL`), and the limits
  (no group fix for tvOS apps, `data/appfiles` not listed, a turned-off Apple TV only turned on by the admin).
- `pymobiledevice3` 11.61.1 `--help`: `remote pair` (`--name`, `--udid`), `apps install` (`--remotepairing`, `--udid`),
  `remote delete-pair <udid>`, `remote rsd-info --remotepairing`, `apps query --remotepairing`.

## Found while writing

- A friend who browses on an iPhone can't use the Apple TV section there to install, because the commands run on a
  computer. The doc therefore says to copy the signed DOWNLOAD IPA link (touch and hold, Copy Link) and open it on the
  computer, or `curl` it. The link must keep the name the commands use (`<name>.ipa`).
- A One iPhone invite guest can't see the section in a computer's browser. The doc therefore gives the link route only
  for the guest, and the register-again route only for a friend with the password, who can do it on the computer.

## Tried that failed

Nothing.

## Not verified

- No command was run against a real Apple TV in this task. The commands come from the F37 spike, and `--help` was checked
  against pymobiledevice3 11.61.1 only.
- The Xcode route (`xcrun devicectl`) and Apple Configurator: not tried.
- Windows and macOS pymobiledevice3 routes: not tried.
- Copy Link from the DOWNLOAD IPA button on an iPhone (touch and hold): not tried.
- Registering again from a computer's browser (the password friend): read from the code, not clicked through.
- Whether tvOS ever asks for Developer Mode: not known, so the doc doesn't say.
- How the Markdown renders on GitHub: not previewed.
