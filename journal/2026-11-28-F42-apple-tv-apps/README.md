# F42: Apple TV apps on the Apps tab

Status: done. A signed tvOS app is no longer offered with the iPhone GET button. It goes in its own Apple TV section,
with a DOWNLOAD IPA button and two install commands.

## Why

tvOS has no itms-services, so the GET button can't install an Apple TV app. F37's spike found two routes that work
without a root shell:

- Linux, Windows or Mac: `pymobiledevice3 remote pair`, then `pymobiledevice3 apps install --remotepairing App.ipa`.
  It installed a zsign-signed tvOS app on tvOS 26.5 from Linux.
- Mac: `xcrun devicectl device install app --device <UDID> App.ipa`.

F41 signs tvOS apps with the tvOS profile, and F40 registers the Apple TVs, so the last step is to show the apps and
the commands.

## What was done

- app.py, home():
  - signed IPAs whose DTPlatformName is appletvos (is_tvos_ipa, F41) are taken out of Apps and Third-party apps, so they
    never get a GET button;
  - a new "Apple TV" section (id=tvapps) comes after Apps. Each tvOS app has a blue DOWNLOAD IPA button (it shows
    Signing… while the app signs) and two commands, each with a COPY button: the pymobiledevice3 one and the devicectl one.
- The file name in the commands is shell-quoted with shlex.quote.
- The devicectl --device is the viewer's Apple TV UDID when they have exactly one, else <UDID>.
- A footer says to download on a computer paired with the Apple TV, and how to pair pymobiledevice3 once. With
  <UDID> in the command (the admin, or several Apple TVs), it also says where Xcode shows the UDID (spec review fix).
- my_apple_tvs() decides who sees the section:
  - admin: all Apple TVs in the tvOS profile;
  - invite guest: the Apple TV on the invite;
  - friend: the Apple TVs they registered on Settings → Apple TV. remember_my_tv() keeps them in the session and in
    DATA/tv-owners.json under their iPhone's UDID (from the device cookie), so they last past the session.
  - A friend with no Apple TV never sees the section.
  - An Apple TV that is turned off (taken out of the profile) takes its section away.
- New route /tv/<name>.ipa: it needs a signed link (check_sig), answers 404 unless the app is a tvOS app, and is sent as
  an attachment.
- test_app.py, F42 block at the end, after the F40 tests:
  - a friend with no Apple TV sees no section;
  - a friend and a guest see their own UDID in the devicectl command; the admin sees <UDID>;
  - the download works with a signature, gives 403 without one, and 404 for an iOS app;
  - a turned-off Apple TV hides the section.

## Tried that failed

The first test run expected the iPhone app's GET button for a friend who was not enrolled. An unenrolled viewer gets the
lock ("Register first"), so the test now counts that instead.

## Not verified

- Not seen on a real iPhone or in a browser, so there is no screenshot. The section's look and the COPY button were
  checked only through the rendered HTML in the tests. navigator.clipboard needs HTTPS; on plain HTTP the button selects
  the command instead.
- The commands were not run against a real Apple TV in this task. They are the ones F37 ran.
- With more than one Apple TV paired to the computer, which one `pymobiledevice3 apps install --remotepairing` picks was
  not checked (F37 had one Apple TV). The command names no device.
- Each Apps page load opens every signed IPA's zip to read DTPlatformName. That is fine for a few dozen apps; it was not timed.
- A friend who signed in with the shared password, registered an Apple TV with no registered iPhone, and then lost the
  session cookie no longer sees the section. Only the session and the iPhone UDID remember it.
