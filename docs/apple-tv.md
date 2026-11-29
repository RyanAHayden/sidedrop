# Apple TV

SideDrop can sign apps for an Apple TV as well as for iPhones, with the same certificate. This page is for the person
who runs SideDrop and for friends who want apps on an Apple TV. It goes further than the iPhone walkthrough in
[become-a-distributor.md](become-a-distributor.md): an Apple TV can't register itself from a web page, so some steps
are done from a computer.

## How it differs from iPhone

- tvOS can't install a profile. It has no Safari and no `itms-services`, so there is no Register button and no install
  from a link on the Apple TV.
- The Apple TV's UDID is typed in by hand.
- Apps are installed from a computer that is paired with the Apple TV and on the same network, or by the server when it
  is paired with the Apple TV and on the same network. Each install and update is still started by hand.
- iFizBox is not offered for an Apple TV.

## For the distributor

You need no extra setup. Put a tvOS IPA in `data/apps/`, or list the app in an AltStore source. A tvOS app is one whose
Info.plist has `DTPlatformName` set to `appletvos`. It is signed once an Apple TV is enabled. With none enabled, it
isn't signed.

Apple TVs are kept on **Apple TV tab → Pair Apple TV → Manage Apple TVs**. There you add one (a name and its UDID), see the list, rename one, or turn
one off. Turning on an Apple TV that was turned off is for the admin only.

Apple TVs go in their own tvOS ad hoc profile, not the iPhones' one. Only tvOS apps are signed with it. The profile is
described in [developer-account.md](developer-account.md#4-iphones-and-the-profile).

## Pair the Apple TV

Pairing lets a computer read the Apple TV's UDID and install apps on it. Do it once per computer.

1. On the Apple TV, open **Settings → Remotes and Devices → Remote App and Devices** and leave it there. The Apple TV
   only offers pairing while that screen is open.
2. On the computer, install pymobiledevice3, for example with `uv tool install pymobiledevice3` or
   `pipx install pymobiledevice3`. The version used for testing is 11.61.1.
3. Run `pymobiledevice3 remote pair`. Someone at the Apple TV reads the PIN it shows, and you type that PIN on the
   computer.
4. If more than one Apple TV is offering pairing, `--name <name>` picks one of them. `--udid <identifier>` does the same
   by identifier. See `pymobiledevice3 remote pair --help`.

`pymobiledevice3 remote browse` then lists the Apple TV on the network. No root or `sudo` is needed.

To pair again, first delete this computer's pairing record for that Apple TV with
`pymobiledevice3 remote delete-pair <udid>`.

On a Mac with Xcode, pair the Apple TV in **Window → Devices and Simulators** instead.

## Find the UDID

Without a Mac, after pairing, run:

```bash
pymobiledevice3 remote rsd-info --remotepairing
```

The value of `UniqueDeviceID` is the UDID.

On a Mac, open Xcode's **Window → Devices and Simulators**, pick the Apple TV and copy its **Identifier**. Apple
Configurator also shows a UDID for a paired Apple TV. That is from Apple's documentation and hasn't been tried here.

An Apple TV's UDID has one of two forms:

- 40 hex digits. The Apple TV 4K (2nd generation) used for testing has this form.
- 8 hex digits, a dash, then 16 hex digits.

Don't guess the form from the chip or model: that Apple TV has an A12, and A12 iPhones use the second form.

Type the UDID as it is read. If SideDrop says it isn't a UDID, check the form first.

## Register it

Register each Apple TV by its UDID and a name. Apple then registers it with the developer account.

- **The admin** adds it on **Apple TV tab → Pair Apple TV → Manage Apple TVs**.
- **A friend** adds it on **Settings → Apple TV**. For the admin, Settings → Apple TV opens the Apple TV tab instead.
- **A guest from a One iPhone invite** can register one Apple TV the same way.

Apple sets the device class from its own records, so only a real Apple TV's UDID works. A UDID that Apple takes as
another kind of device is turned off again and refused. It still uses one of the Apple TV slots until the membership
renews.

Apple may say the Apple TV is still being processed. That can take up to a day. SideDrop asks Apple again, and signs
the Apple TV apps once the Apple TV is on.

## Install apps

Friends and guests see an **Apple TV** section on the **Apps** tab. It appears only when there is a tvOS app and the viewer
has an Apple TV that tvOS apps are signed for. Who sees it:

- a guest from a One iPhone invite, for its Apple TV;
- a friend who registered an Apple TV, for the ones they registered. This is remembered in the browser session that
  registered it, and under their registered iPhone.

The admin doesn't see that section. The admin's Apple TV apps are on the **Apple TV** tab, with **DOWNLOAD IPA** and one
**INSTALL** row per paired Apple TV.

Each app in the section has a **DOWNLOAD IPA** button. The download link is signed. It works without signing in, so `curl`
or `wget` can use it, and it lasts 7 days. Friends and guests see DOWNLOAD IPA only, no INSTALL.

### Install from the server

INSTALL is for the admin only. The server sends the signed app to the Apple TV itself, so no computer is needed. The
server must be on the same network as the Apple TV. compose.yaml runs it with host networking so it can find Apple TVs.

Pair the Apple TV with the server first. This is separate from pairing a computer (see [Pair the Apple TV](#pair-the-apple-tv)),
and needs no pymobiledevice3 and no computer:

1. On the Apple TV, open **Settings → Remotes and Devices → Remote App and Devices** and stay there.
2. On SideDrop, open **Apple TV tab → Pair Apple TV**, tap **Find Apple TVs**, pick the Apple TV, type the PIN it
   shows, and tap **Pair**.

Pairing also registers the Apple TV with Apple. The server reads its UDID over the new pairing and registers it the way
the Register Apple TV form does, so there is no separate **Register** step. The Pair page then shows **Registered**,
**Apple is still adding it**, or Apple's error, and the Paired list shows each Apple TV's status. If the server can't
read the UDID, the page says so. Then add it by its UDID under **Manage Apple TVs** (see [Find the UDID](#find-the-udid)).
The Apple TV must also be on. Finding its UDID by hand still needs a computer (Linux, Windows or Mac, see
[Find the UDID](#find-the-udid)). An Apple TV paired before the server read UDIDs shows **Not checked with Apple** in the
Paired list; INSTALL an app on it, or pair it again, to check it.

Then, on the Apple TV tab, each Apple TV app has one **INSTALL** row per paired Apple TV. Tap it. The row shows Finding…,
Connecting…, Sending the app… (no percent), Installing… N%, then Installed. or the error. The row is hidden while the app
shows Signing…. One install runs per Apple TV at a time. An install that is silent for 30 minutes is stopped, since a
big app's upload prints nothing.

If INSTALL says the Apple TV refused this server's pairing, pair it again. A change of the server's hostname can cause
this for a pairing made by an earlier SideDrop, which did not store `host_identifier` in the pairing record. Pairing
again stores it.

### Get the IPA onto the computer

For an Apple TV the server can't reach, such as a friend's in another house, get the IPA onto a computer paired with
that Apple TV, and install it there by hand.

- If the computer's browser shows the Apple TV section (a friend's or guest's view, see the last point), click
  **DOWNLOAD IPA** and keep the file name `<name>.ipa`, which the commands below use. The admin's **DOWNLOAD IPA** is on
  the Apple TV tab.
- If you browse on an iPhone, touch and hold **DOWNLOAD IPA**, choose **Copy Link**, and open the link on the computer.
  Or run `curl -o <name>.ipa '<link>'`. Keep the name the commands below use.
- A friend who signs in with the password (not a One iPhone invite guest) can instead sign in on the computer and
  register the same UDID again on **Settings → Apple TV** there. The section then shows in that browser.

### Without a Mac

pymobiledevice3 needs no Mac. Only Linux has installed with it so far.

In the folder with the IPA, type this, with `App.ipa` standing for the file's name (`<name>.ipa`):

```bash
pymobiledevice3 apps install --remotepairing App.ipa
```

This was tried from Linux and took a few seconds.

With several Apple TVs paired, add `--udid <identifier>`, the identifier the pairing record is stored under. It is
required when there is more than one. See `pymobiledevice3 apps install --help`.

To check what is installed:

```bash
pymobiledevice3 apps query --remotepairing <bundle id>
```

### With a Mac

After pairing in Xcode, type this in the folder with the IPA, and put the Apple TV's UDID or its name in place of
`<UDID or name>`:

```bash
xcrun devicectl device install app --device <UDID or name> App.ipa
```

This hasn't been tried. If `xcrun` says it is unable to find `devicectl`, set
`DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer` first.

## Limits

- 100 Apple TVs per developer account per membership year, counted apart from iPhones. A turned-off Apple TV keeps its
  slot until the membership renews.
- Apps stop opening when the certificate expires, as on iPhone. Then they must be signed again and installed again, with
  INSTALL or from a computer.
- New app versions are not pushed to the Apple TV. Install them again with INSTALL or from a computer.
- App files in `data/appfiles/` are not listed in the Apple TV section.
- One App ID is used for every app. The iOS group fix is not applied to tvOS apps.
- Friends can't turn on an Apple TV that was turned off.
- Each One iPhone invite registers one Apple TV.
- Anyone with a download link can use it for 7 days.

## What has been tried

Tried: an Apple TV 4K (2nd generation) on tvOS 26.5, with a small test app signed with zsign, from Linux. Pairing, the
UDID, installing and launching all worked. The test app was removed afterwards.

Tried on 2026-11-28: the install step behind INSTALL (see [Install from the server](#install-from-the-server)),
run from a TrueNAS server with a small test app and a pairing record copied from a computer, with `host_identifier`
added to it. The app installed. This ran in a throwaway container with host networking, not in the live SideDrop app
and not from the page. The record was a computer's pairing with the Apple TV, not one made by Pair Apple TV. The test
app was removed afterwards.

Not tried:

- pymobiledevice3 on Windows;
- installing from a Mac, with pymobiledevice3 or `xcrun devicectl` (before pairing, a Mac was checked with both and
  neither listed the Apple TV; it was not tried again after pairing);
- pairing in Xcode, and Apple Configurator;
- other Apple TV models and tvOS versions;
- real third-party tvOS apps, including ones with extensions;
- how long a pairing lasts;
- the whole flow through SideDrop's own pages on a real Apple TV;
- INSTALL on the live page, end to end;
- Pair Apple TV on a real Apple TV;
- installing a large app (only a very small one was installed).

## When it doesn't work

- The Apple TV only offers pairing while **Settings → Remotes and Devices → Remote App and Devices** is open on it.
- SideDrop says the UDID isn't one: check its form (see [Find the UDID](#find-the-udid)).
- A friend's or guest's Apple TV section on the Apps tab is missing when there is no tvOS app, when no Apple TV is on (it
  is still waiting for Apple, or was turned off), or when this browser isn't the one that registered the Apple TV. The
  admin's Apple TV tab shows "No Apple TV apps yet" when there is no tvOS app.
- No INSTALL row under an Apple TV app on the Apple TV tab: it needs an Apple TV paired with the server
  (**Apple TV tab → Pair Apple TV**), and the row is hidden while the app shows Signing…. INSTALL is for the admin only,
  so a friend's section shows DOWNLOAD IPA with no INSTALL row.
- INSTALL didn't find the Apple TV (the page says "The server didn't find `<name>` on the network."): check that the
  Apple TV is on, awake and on the same network as the server.
- INSTALL says "The Apple TV refused this server's pairing.": pair it again in **Apple TV tab → Pair Apple TV**.
  The TV must be on **Settings → Remotes and Devices → Remote App and Devices** while pairing.
- INSTALL says "`<name>` already has `<app>` from the App Store or another signer.": the Apple TV already has an app
  with the same bundle ID, signed by someone else (tvOS reports `MismatchedApplicationIdentifierEntitlement`). This is
  most often the App Store app: MuTube keeps YouTube's bundle ID, so it can't replace the App Store YouTube. Delete the
  app on the Apple TV, then press INSTALL again.
