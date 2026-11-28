# F37: Apple TV spike (tvOS ad hoc profile, zsign, install without a Mac)

Status: done. A TVOS_APP_ADHOC profile was made for a real Apple TV, zsign signed a tvOS IPA with it, and it was installed and launched on the Apple TV from Linux with pymobiledevice3, no Mac.

Screenshot: [tv-running.png](tv-running.png), the test app running on the Apple TV, taken with `pymobiledevice3 developer dvt screenshot`.

![SideDrop tvOS spike running on the Apple TV](tv-running.png)

## Result (after pairing, 2026-11-28)

| Step | Result |
|---|---|
| Pairing | From omarchy-desktop: `pymobiledevice3 remote pair`, with the TV on Settings > Remotes and Devices > Remote App and Devices. A person at the TV types the PIN. The pairing record is in `~/.local/share/pymobiledevice3`. `pymobiledevice3 remote browse` then shows the TV over wifi (192.168.0.20). |
| UDID | `pymobiledevice3 remote rsd-info --remotepairing`: UniqueDeviceID (an old-style UDID, 40 hex digits, read off the device itself: this A12 Apple TV does not use the 8-16 form A12 iPhones have, so code must take both forms), DeviceClass AppleTV, ProductType AppleTV11,1, tvOS 26.5. The earlier guess AppleTV14,1 was wrong. |
| POST /devices | name "r/office/tv", platform IOS, that UDID: 201, deviceClass APPLE_TV, model "Apple TV 4K (2nd generation)", PROCESSING. This confirms that Apple registers an Apple TV as platform IOS with deviceClass APPLE_TV. |
| POST /profiles TVOS_APP_ADHOC | "sidedrop tvos spike F37", App ID com.ryha.sideload (24JGRF453L), cert W8YLH6X2D2, that device: 201, ACTIVE, expires 2027-10-29 (the cert's expiry). The API's platform field says IOS. The profile's own plist says Platform [tvOS], application-identifier S8NFX3A2LT.com.ryha.sideload. |
| POST /profiles IOS_APP_ADHOC | "sidedrop ios spike F37" with the Apple TV plus one iPhone: 409 "Invalid deviceClass for profile type." Apple refuses an iOS profile that holds an Apple TV. |
| zsign v1.1.2 | `HelloTV.ipa` signed with `cert.p12` and the tvOS profile (its `profileContent` from the POST answer, base64-decoded to a .mobileprovision), written as `HelloTV-tv.ipa`, the file installed below. The bundle id com.ryha.sideload.tvspike is kept; zsign writes the profile's entitlements into the signature, so the app's application-identifier is S8NFX3A2LT.com.ryha.sideload (the explicit App ID), as sidedrop's iPhone signing does. tvOS accepted that mismatch (ProfileValidated true below). |
| Install, no Mac | `pymobiledevice3 apps install --remotepairing HelloTV-tv.ipa`. No root, no sudo; it builds its own userspace tunnel. Upload, then VerifyingApplication through InstallComplete, "Installation succeed" in about 5 s. |
| Verify | `pymobiledevice3 apps query --remotepairing com.ryha.sideload.tvspike`: ProfileValidated true, SignerIdentity Apple Distribution (S8NFX3A2LT). |
| Launch | `pymobiledevice3 developer dvt launch --remotepairing com.ryha.sideload.tvspike`: "Process launched with pid 10193". The screenshot shows "SideDrop tvOS spike" on screen. tvOS accepts a zsign-signed ad hoc app at run time. `dvt launch` and `dvt screenshot` worked without mounting a developer disk image by hand. |

So no Mac is needed. Pairing is done once (a person at the TV types a PIN), then pymobiledevice3 does the rest. pymobiledevice3 runs on Linux, Windows and macOS; only Linux was tried.

Xcode route (not tried, not needed): pair in Xcode's Devices and Simulators window, then `xcrun devicectl device install app --device <UDID or name> App.ipa`.

Cleanup, done:
- App uninstalled from the TV (`apps query` returns {}).
- Spike tvOS profile 7YRD4TGKYU deleted (204).
- `~/f37-spike` on the MacBook removed.
- Left on purpose: the placeholder device (DISABLED), `r/office/tv` (DISABLED, registered, ready for F39 and F40), and this desktop's pairing with the TV.

## Consequence for F39

`regen_profile()` (app.py) fetches all ENABLED platform IOS devices, DELETEs the existing "sidedrop adhoc" profile, then POSTs the new one. With an enabled Apple TV in that list, the POST is refused after the delete, so the live server would be left with no profile. The office Apple TV was therefore ENABLED only for a few minutes (18:14–18:17 UTC, 2026-11-28), then PATCHed to DISABLED. Checked afterwards, the live "sidedrop adhoc" profile (CSGS824568, created 18:10 UTC that day, before the TV was registered) is ACTIVE and holds the 11 iPhones only.

The iOS profile must filter devices by deviceClass. Turn the Apple TV on again only once F39 is live. Manage > iPhones (the app.py device list, filter[platform]=IOS) lists Apple TVs too.

## Before pairing (earlier refusals, kept)

This was the state before the TV was paired. It explains why the Apple TV steps above were needed.

Status then: interim. The tvOS build and zsign signing worked. The install on a real Apple TV waited on pairing, because a TVOS_APP_ADHOC profile needs that TV's UDID registered first, and the UDID needs pairing.

| Check | Result |
|---|---|
| Devices in the account | 11, all platform IOS, deviceClass IPHONE, ENABLED. No Apple TV. |
| App ID `com.ryha.sideload` (id 24JGRF453L) | platform UNIVERSAL |
| POST /profiles, TVOS_APP_ADHOC, one iPhone | 409 ENTITY_ERROR "Invalid deviceClass for profile type." |
| Same with an empty devices list | 409 ENTITY_ERROR.RELATIONSHIP.REQUIRED (`devices` is required) |
| POST /devices (name, platform, udid only) | A made-up A15-style UDID 00008110-001C5A3E2E91801E, "F37 spike placeholder Apple TV", came back 201 with deviceClass IPOD, PROCESSING, then ENABLED about a minute later, still IPOD. Apple sets the class from its own records of the hardware, so only a real Apple TV's UDID becomes APPLE_TV. |
| TVOS_APP_ADHOC with that IPOD device | 409 "Invalid deviceClass for profile type." |
| tvOS IPA | `HelloTV.ipa`, 5 KB. Mach-O LC_BUILD_VERSION platform 3 (tvOS), minos 17.0, sdk 26.2. |
| zsign v1.1.2 signing | "Signed OK", 0.009 s, with `cert.p12` (Apple Distribution, cert W8YLH6X2D2, expires 2027-10-29) and the iOS ad hoc profile. On the Mac, `codesign --verify --strict -vvv`: "valid on disk", "satisfies its Designated Requirement", Authority Apple Distribution (S8NFX3A2LT). |
| Apple TVs on the network | avahi showed two, both tvOS 26.5: `r/office/tv` (192.168.0.20) and another household's TV (AppleTV14,1, left alone). Neither offered manual pairing; that shows only while the TV is on Settings > Remotes and Devices > Remote App and Devices. The office TV is an AppleTV11,1, not the AppleTV14,1 guessed here. |
| Apple TV on the Mac | `xcrun devicectl list devices` (with DEVELOPER_DIR set) listed only the iPhone. `pymobiledevice3 remote browse` (11.61.1) found no devices on the Mac. |

Zsign does not check the platform: it signed the tvOS Mach-O like an iOS one. The iOS ad hoc profile's Platform array is [iOS, xrOS, visionOS] with no tvOS, so a TV would refuse it. A TVOS_APP_ADHOC profile is needed.

## How

- Key: the App Store Connect API key PFAXKX35NV, team S8NFX3A2LT, from `~/sync/default/signing/other/`. Its `.p8` content is not written here.
- API calls with `asc.py`, one call each: `uv run -q --no-project --with 'pyjwt[crypto]' --with requests python asc.py METHOD PATH [k=v…] [@body.json]`. It prints the status and the JSON.
- Profile test named "sidedrop tvos spike F37", so the live "sidedrop adhoc" profile was not touched.
- tvOS build on the MacBook (`ssh mba`, Xcode 26.3, tvOS 26.2 SDK) with swiftc alone, no Xcode project: `xcrun -sdk appletvos swiftc -parse-as-library -target arm64-apple-tvos17.0 -O main.swift -o Payload/HelloTV.app/HelloTV`. Info.plist from `hello/`: bundle `com.ryha.sideload.tvspike`, DTPlatformName appletvos, UIDeviceFamily 3. Zipped as `HelloTV.ipa`.
- Signing on Linux with zsign v1.1.2 (static musl build, the same version and sha256 as the Dockerfile), using `cert.p12`: first with the iOS profile `~/sync/default/signing/adhoc.mobileprovision` (before pairing, to test zsign alone), then with the tvOS profile, giving `HelloTV-tv.ipa`.
- Placeholder device: registered, then PATCHed to DISABLED (device id XZ59NA9M76). Apple never deletes devices, so it stays in the account, holds one of the 100 iPod-class slots until the membership year renews, and shows as an off row in Manage > iPhones. It was ENABLED for about 2 minutes, while the live server's `regen_profile` (all ENABLED IOS devices) could have picked it up. That is harmless for an iOS profile, since IPOD is valid there.

## Tried that failed

- `xcrun devicectl` and `xcodebuild` on `mba` without `DEVELOPER_DIR`: "unable to find utility devicectl". `xcode-select` points at the Command Line Tools. Setting `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer` works.
- `plutil -extract Platform json` on the profile: "invalid object in plist for destination format", because the profile holds dates. PlistBuddy worked.
- pymobiledevice3's `remote start-tunnel` (classic) needs root, and sudo here asks for a password. The `remote` commands build their own no-root tunnel instead.

## Files

- `asc.py`: the one-call App Store Connect helper used above.
- `hello/main.swift`, `hello/Info.plist`: the tvOS test app source and plist.
- `tv-running.png`: the test app running on the Apple TV (`pymobiledevice3 developer dvt screenshot`).

## Not verified

- Apple TV models other than AppleTV11,1, and tvOS versions other than 26.5.
- The Windows and macOS pymobiledevice3 routes (Linux only was tried).
- A real third-party tvOS app with extensions.
- The Xcode route, `xcrun devicectl device install app` (not tried; no need).
- Whether installs keep working after the desktop's pairing record ages.
- sidedrop itself making the tvOS profile (that is F39).
