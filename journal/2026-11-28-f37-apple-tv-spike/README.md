# F37: Apple TV spike (tvOS ad hoc profile, zsign, install without a Mac)

Status: interim. The tvOS build and zsign signing work. The install on a real Apple TV waits on the person pairing the office Apple TV (`r/office/tv`), because a TVOS_APP_ADHOC profile needs that TV's UDID registered first, and the UDID needs pairing.

## Result

Apple refuses a tvOS ad hoc profile until a real Apple TV is in the account. The IPA itself builds and signs.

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
| Apple TVs on the network | avahi shows two, both tvOS 26.5: `r/office/tv` (AppleTV14,1, 192.168.0.20) and "Matthew & Alyssa's TV" (AppleTV11,1, someone else's, left alone). Neither offers manual pairing; that shows only while the TV is on Settings > Remotes and Devices > Remote App and Devices. |
| Apple TV on the Mac | `xcrun devicectl list devices` (with DEVELOPER_DIR set) lists only the iPhone. `pymobiledevice3 remote browse` (11.61.1) finds no devices. |

Zsign does not check the platform: it signed the tvOS Mach-O like an iOS one. The iOS ad hoc profile's Platform array is [iOS, xrOS, visionOS] with no tvOS, so a TV would refuse it. A TVOS_APP_ADHOC profile is needed.

## How

- Key: the App Store Connect API key PFAXKX35NV, team S8NFX3A2LT, from `~/sync/default/signing/other/`. Its `.p8` content is not written here.
- API calls with `asc.py`, one call each: `uv run -q --no-project --with 'pyjwt[crypto]' --with requests python asc.py METHOD PATH [k=v…] [@body.json]`. It prints the status and the JSON.
- Profile test named "sidedrop tvos spike F37", so the live "sidedrop adhoc" profile was not touched.
- tvOS build on the MacBook (`ssh mba`, Xcode 26.3, tvOS 26.2 SDK) with swiftc alone, no Xcode project: `xcrun -sdk appletvos swiftc -parse-as-library -target arm64-apple-tvos17.0 -O main.swift -o Payload/HelloTV.app/HelloTV`. Info.plist from `hello/`: bundle `com.ryha.sideload.tvspike`, DTPlatformName appletvos, UIDeviceFamily 3. Zipped as `HelloTV.ipa`.
- Signing on Linux with zsign v1.1.2 (static musl build, the same version and sha256 as the Dockerfile), using `cert.p12` and `~/sync/default/signing/adhoc.mobileprovision`.
- Placeholder device: registered, then PATCHed to DISABLED (device id XZ59NA9M76). Apple never deletes devices, so it stays in the account, holds one of the 100 iPod-class slots until the membership year renews, and shows as an off row in Manage > iPhones. It was ENABLED for about 2 minutes, while the live server's `regen_profile` (all ENABLED IOS devices) could have picked it up. That is harmless for an iOS profile, since IPOD is valid there.

## Consequence for F39

`regen_profile()` fetches all ENABLED platform IOS devices. Once a real Apple TV is registered it will be in that list, and Apple refuses a device class that does not match the profile type. So the iOS profile must filter by deviceClass. F39 already says the iOS profile stops listing Apple TVs. Manage > iPhones (the app.py device list, filter[platform]=IOS) will list Apple TVs too.

## Files

- `asc.py`: the one-call App Store Connect helper used above. Not changed.
- `hello/main.swift`, `hello/Info.plist`: the tvOS test app source and plist. Not changed.

## Tried that failed

- `xcrun devicectl` and `xcodebuild` on `mba` without `DEVELOPER_DIR`: "unable to find utility devicectl". `xcode-select` points at the Command Line Tools. Setting `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer` works.
- `plutil -extract Platform json` on the profile: "invalid object in plist for destination format", because the profile holds dates. PlistBuddy worked.
- pymobiledevice3's `remote start-tunnel` (classic) needs root, and sudo here asks for a password. The `remote` commands build their own no-root tunnel instead.

## Not verified

- A TVOS_APP_ADHOC profile actually made. It needs a real Apple TV registered, which needs its UDID, which needs pairing with a person at the TV.
- Install on the Apple TV, by pymobiledevice3 (`remote pair --name NAME`, the TV shows a PIN to type in) or by Xcode (`xcrun devicectl device install app --device <UDID or name> App.ipa` after pairing in the Devices window).
- Whether tvOS accepts a zsign-signed app at run time.
- Whether an IOS_APP_ADHOC profile refuses an APPLE_TV device. Expected from the 409 above; not tried.
- Cleanup pending: the MacBook folder `~/f37-spike` is to be deleted at the end.
