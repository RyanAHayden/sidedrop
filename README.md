<p align="center"><img src="docs/img/icon-rounded.png" alt="SideDrop icon" width="120"></p>

<h1 align="center">SideDrop</h1>

<p align="center"><b>Share your Apple developer account and help your friends sideload apps.</b><br>
A password-protected site you run yourself: friends register their iPhone once, and every app on it is signed for them
with your certificate, ready to install from Safari.</p>

<div align="center"><img alt="Python 3.13" src="https://img.shields.io/badge/python-3.13-3776ab?logo=python&logoColor=white">
<img alt="Flask" src="https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white">
<img alt="Runs in Docker Compose" src="https://img.shields.io/badge/docker-compose-2496ed?logo=docker&logoColor=white">
<img alt="Signs with zsign" src="https://img.shields.io/badge/signing-zsign-6c757d">
<img alt="Up to 100 iPhones per account" src="https://img.shields.io/badge/iPhones-up%20to%20100-lightgrey"></div>

<p align="center">
  <img src="docs/img/apps.png" alt="The Apps tab on a registered iPhone" width="30%">
  <img src="docs/img/install.png" alt="Installing an app that needs a file beside it" width="30%">
  <img src="docs/img/manage.png" alt="Manage, the admin's menu" width="30%">
</p>

> [!NOTE]
> SideDrop uses **ad hoc** signing, which Apple allows for up to 100 iPhones per developer account and year. It does
> not get around that limit, and everyone who installs iFizBox from it can pull your certificate out of the app: share
> it with people you trust. See [Limits](#limits).

## Contents

- [What it is](#what-it-is)
- [Screenshots](#screenshots)
- [Quick start](#quick-start)
- [What the admin can do](#what-the-admin-can-do)
- [Apple TV](#apple-tv)
- [Configuration](#configuration)
- [Apps, sources and files](#apps-sources-and-files)
- [Limits](#limits)
- [Development](#development)
- [License](#license)

## What it is

You have an Apple developer account; your friends don't. SideDrop puts the account behind one web page, so friends
can install the apps you share on their own iPhones without a computer, a cable or a certificate of their own.

1. A friend opens the site in Safari, types the password (or opens an [invite link](#what-the-admin-can-do)), turns
   off Stolen Device Protection (the page walks through it with screenshots) and taps **Register iPhone**. They
   install the small profile it downloads.
2. iOS sends the server the phone's UDID. SideDrop registers the device with Apple through the App Store Connect API,
   regenerates the ad hoc profile and re-signs every app in the background.
3. Safari comes back to the site at once. Each app reads **Signing…** until it is signed for the new iPhone, then has an
   **Install** button.

That's once per iPhone. After that:

- **Apps** lists your apps and, under **Third-party apps**, other people's, mirrored from AltStore sources. An app can
  bring files with it (a game pack, say), listed under its Install button. Every row offers the current version to
  install; SideDrop doesn't track what each phone installed or announce updates (iFizBox does that on the phone).
- **iFizBox** installs [iFizBox](https://ifizbox.com), a package manager that signs apps on the phone, with your
  certificate and your sources already inside it. Once iOS is installing it, the Apps tab's iFizBox card says **OPEN**
  and the iFizBox page's button says **Open iFizBox**; both open iFizBox. Reloading the page brings **INSTALL** back.
- **Files** shows files the admin shared with everyone.

SideDrop serves the apps you put on it and nothing else. For their own IPAs and apps from any other source, friends
use iFizBox.

```mermaid
graph TD
  F[Friend's iPhone] -->|password, Register iPhone| S[SideDrop]
  F -->|profile sends the UDID| S
  S -->|register device, new ad hoc profile| A[App Store Connect API]
  S -->|zsign every IPA| I[Signed apps]
  I -->|itms-services install| F
```
<!-- Experimental: if rendering fails, preview on GitHub -->

## Screenshots

What a friend sees: a local run with demo data (made-up apps, iPhones and account; nothing from a real server) at the
iPhone 18 Pro's screen size, framed in its bezel. [`docs/readme_shots.py`](docs/readme_shots.py) makes them again.

<p align="center">
  <img src="docs/img/apps.png" alt="Apps: the apps and their GET buttons" width="30%">
  <img src="docs/img/install.png" alt="Install: an app that brings a file" width="30%">
  <img src="docs/img/settings.png" alt="Settings: this iPhone's status" width="30%">
</p>

## Quick start

You need an Apple Developer Program membership, a machine with Docker that stays on, and HTTPS with a real
certificate (a domain behind a reverse proxy, a Cloudflare Tunnel or `tailscale funnel 8080`): iOS won't install
profiles or apps over plain HTTP or a self-signed certificate.

> [!TIP]
> New to all this? [docs/become-a-distributor.md](docs/become-a-distributor.md) goes from the Apple account through
> Docker Compose and HTTPS to the setup screen, step by step.

**1. Make an App Store Connect API key.** In App Store Connect → Users and Access → Integrations → Keys, make one key
with the **Admin** role and download `AuthKey_<Key ID>.p8`. Note the Issuer ID above the list. SideDrop makes the
certificate and the App ID with it ([docs/developer-account.md](docs/developer-account.md) has the details, and a
**Manual setup** for a key that can't make certificates).

**2. Start the server.**

```bash
git clone https://github.com/RyanAHayden/sidedrop.git && cd sidedrop
cp .env.example .env            # set PUBLIC_URL=https://<your domain>; the rest can stay empty
mkdir -p data && sudo chown 568:568 data
SIDEDROP_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build
```

It listens on port 8080 and keeps everything in `./data`, which must be owned by UID 568.

**3. Finish on your iPhone.** Open the site and sign in with the default password, **`sidedrop`**; it opens only the
setup screen. Set the two passwords, tap **Choose API Key** and pick the `.p8` (the Key ID comes from its name), fill
in the Issuer ID and an App ID, and **Save**. SideDrop makes the App ID and an Apple Distribution certificate, and the
default password stops working.

<p align="center"><img src="docs/img/crop-setup.png" alt="The setup screen filled in: two passwords, the API key, its Issuer ID and the App ID" width="239"></p>

**4. Register your own iPhone first**, then send friends the link and the password, or an invite link from Manage.
Upload IPAs on **Manage → Your IPAs**, or put them in `data/apps/`, or list AltStore sources (see [Apps, sources and files](#apps-sources-and-files)).

## What the admin can do

Sign in with the admin password instead of the friends' one and **Settings → Manage** appears. Friends never see it.

<p align="center">
  <img src="docs/img/iphones.png" alt="iPhones: every device on the account; a switch takes one out of the profile" width="32%">
  <img src="docs/img/signing.png" alt="Signing: the certificate, App ID and API key; a new certificate in one tap" width="32%">
  <img src="docs/img/passwords.png" alt="Passwords: change the friends' or the admin password" width="32%">
</p>
<p align="center">
  <img src="docs/img/invites.png" alt="Invite Friends: a link for anyone, or one that registers one iPhone" width="32%">
  <img src="docs/img/files.png" alt="Files for Friends: two files uploading" width="32%">
  <img src="docs/img/sources.png" alt="App Sources: the AltStore sources to mirror and sign" width="32%">
</p>

**iFizBox** edits the sources and settings iFizBox starts with, and Manage warns at the top when the certificate is about
to expire or can't sign. The details are in [docs/configuration.md](docs/configuration.md#manage-in-more-detail).
Apple TVs have [their own section](#apple-tv).

## Apple TV

SideDrop signs apps for an Apple TV with the same certificate as for iPhones. tvOS has no profile or Safari step, so an
Apple TV is registered by its UDID, typed in by hand. iFizBox is not offered for it.

- **Pair Apple TV** (Apple TV tab → Pair Apple TV): on the Apple TV, open **Settings → Remotes and Devices → Remote App
  and Devices** and stay there. Then tap **Find Apple TVs**, pick the Apple TV, type the PIN it shows (the PIN box
  appears once pairing starts) and tap **Pair**. Pairing also registers the Apple TV with Apple. The server must be on
  the same network as the Apple TV.
- **INSTALL** (Apple TV tab, admin only): each Apple TV app has one row per paired Apple TV. The server sends the
  signed app itself, so no computer is needed.
- **Manage Apple TVs** (Apple TV tab → Pair Apple TV → Manage Apple TVs): add one by its name and UDID, see the list,
  rename one or turn one off.
- **Friends** register an Apple TV on **Settings → Apple TV** (so does a guest from a One iPhone invite, for one Apple
  TV). Their Apps tab then has an **Apple TV** section with **DOWNLOAD IPA**, and they install from a computer paired
  with that Apple TV. That is also the way for any Apple TV the server can't reach, like one in another house. tvOS apps
  are signed only once at least one Apple TV is enabled.

The limit is 100 Apple TVs per developer account per membership year, counted apart from iPhones. The steps, the UDID
and what has been tried are in [docs/apple-tv.md](docs/apple-tv.md).

## Configuration

`.env` needs only `PUBLIC_URL`. The setup screen sets the rest, and **Manage → Signing** changes it later. Anything
you do put in `.env` (passwords, API key IDs, `BUNDLE_ID`) wins over both.

Use an explicit App ID such as `com.you.sideload`. SideDrop gives it Push and every other capability Apple's API
allows, and signs each app under it while the app keeps its own bundle ID: it replaces the original app rather than
sitting beside it, and the app's own notifications arrive (Apple delivers them to the bundle ID, whichever team
signed). Some apps, such as Discord, also need app groups and communication and time-sensitive notifications, which
only developer.apple.com sets: [Capabilities](docs/developer-account.md#capabilities). A wildcard (`com.you.*`) still
works, but it renames apps and gets no notifications.

<p align="center"><img src="docs/img/crop-signing.png" alt="Signing's Certificate group: type, expiry, team and App ID" width="239"></p>

Every variable, wildcard App IDs, the data folder and setting up without an iPhone:
[docs/configuration.md](docs/configuration.md).

## Apps, sources and files

- **Your IPAs**: upload them on **Manage → Your IPAs** (signed at once), or drop them in `data/apps/` (signed on the next page load).
- **AltStore sources**: one URL per line on **Manage → App Sources** (or `mirror-sources.txt`); new versions are
  signed within the hour. Other people's apps go under **Third-party sources**, with the bundle IDs to take.
- **Files**: beside an app in `data/appfiles/<ipa name>/`, or for everyone on **Manage → Files for Friends**.

<p align="center"><img src="docs/img/crop-sources.png" alt="App Sources: the source list being edited" width="239"></p>

Editing the lists on GitHub, `deploy.sh`, and having CI sign new releases right away (`POST /sync`):
[docs/configuration.md](docs/configuration.md#apps-sources-and-files).

## Limits

- **100 iPhones** per developer account per membership year. Disabling a device only frees its slot at renewal.
- **100 Apple TVs** per developer account per membership year, counted apart from iPhones. A turned-off Apple TV keeps its
  slot until the membership renews. See [Apple TV](#apple-tv).
- **One year**: ad hoc apps stop launching when the distribution certificate expires. Make a new one on Manage →
  Signing and everything is signed again.
- **Developer Mode** must be on, once per phone. Apple documents it only for development-signed apps, but iOS 27
  asks for it for these Ad Hoc apps too (an iPhone 18 Pro, 2026-11-19), so the page always shows the step and says
  why: "iOS 27 asks for Developer Mode once for apps installed outside the App Store."
- **Speed** is capped by your server's upload bandwidth. Cloudflare's free plan won't cache files this large.
- **Your certificate is shared**: anyone who installs iFizBox from your site can extract it.
- **One App ID for every app**: the apps share a keychain group, so one app could read another's saved sign-ins.

The name people see is SideDrop. The lowercase `sidedrop` stays wherever a deployment or an installed iPhone depends
on it: the repo, the Docker image and TrueNAS app, the `SIDEDROP_*` variables, the profile identifier
`sidedrop.udid`, the ad hoc profile name (`PROFILE_NAME`) and the default password.

## Development

One Flask app (`app.py`, pages included) served by gunicorn, with zsign in the Docker image for signing.

```bash
uv run -q --no-project --with-requirements requirements.txt python test_app.py
```

The tests stub App Store Connect and zsign and need no network. The README's screenshots (needs Apple's iOS 27 UI
Kit for the bezel, read from `~/repos/iFizBox/ref/apple-ios27/` or `--kit PATH`, never committed; `--plain` for
rounded screens without it):

```bash
uv run -q --no-project --with-requirements requirements.txt --with playwright --with pillow python docs/readme_shots.py
```

| Path | What it is |
| --- | --- |
| `app.py` | the whole server: pages, signing, Apple's API, Manage |
| `tvpair.py` | Pair Apple TV: finds Apple TVs over Bonjour and pairs with them (pymobiledevice3) |
| `tvinstall.py` | INSTALL on an Apple TV: finds a paired Apple TV and installs a signed app on it |
| `test_app.py` | the test suite |
| `static/` | the walkthrough screenshots and nav art the pages use |
| `*-sources.txt` | source lists (see above) |
| `Dockerfile`, `compose.yaml`, `deploy.sh` | the image, Compose service and pull-deploy |
| `docs/` | [becoming a distributor](docs/become-a-distributor.md), [the developer account](docs/developer-account.md), [configuration](docs/configuration.md), [Apple TV](docs/apple-tv.md), README screenshots |

## License

[GPL-3.0-or-later](LICENSE). zsign, which the Docker image downloads, is under its own license.
