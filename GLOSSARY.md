# sidedrop glossary

The words for each thing in sidedrop: what the person says, what the app shows and what the code calls it, with
a plain definition and the words to avoid. Kept by `agent-runner glossary` (add, show, forget); no implementation
detail. (Format after mattpocock/skills domain-modeling, MIT.)

## Language

**Apps tab**:
The tab listing every signed app to install.
_Said_: apps page
_On screen_: SideDrop (Apps)
_In code_: t-apps, index()
_Avoid_: home, store

**Settings tab**:
The tab with the Cydia-style rows: this iPhone, Apple TV, Manage, theme.
_Said_: settings
_On screen_: Settings
_In code_: t-settings
_Avoid_: more

**Files tab**:
The tab listing files the admin uploaded for everyone; shown only when there are some.
_Said_: files
_On screen_: Files
_In code_: t-files, FILES
_Avoid_: downloads

**Manage**:
The admin's pages: iPhones, Apple TVs, apps, files, invites, signing.
_Said_: admin, admin settings
_On screen_: Manage
_In code_: /admin, admin_page()
_Avoid_: dashboard

**Friend**:
Someone the admin lets install apps; not the admin.
_Said_: users
_Avoid_: user, client

**Invite**:
A link that lets a guest register one iPhone (and one Apple TV).
_Said_: invite link
_On screen_: Invites
_In code_: /invite/<tok>, /admin/invites
_Avoid_: join link

**Register**:
Adding a device's UDID to the Apple developer account so apps are signed for it.
_Said_: add, enroll
_On screen_: Register Apple TV, Register this iPhone
_In code_: register_apple_tv(), /enroll
_Avoid_: enroll, add device

**Pair Apple TV**:
Linking an Apple TV with the server by its PIN, so the server can install apps on it.
_Said_: pair
_On screen_: Pair Apple TV
_In code_: tvpair.py, /admin/apple-tvs/pair
_Avoid_: connect

**INSTALL**:
The server sending a signed app to a paired Apple TV.
_Said_: apple tv installs
_On screen_: INSTALL
_In code_: tvinstall.py, /tv-install
_Avoid_: push, deploy

**Add IPA**:
The admin uploading an IPA so it is signed and listed.
_Said_: add IPA, upload
_On screen_: Apps (Manage)
_In code_: /admin/apps
_Avoid_: import

**UDID**:
A device's unique ID that Apple registers.
_Said_: udid
_On screen_: UDID
_In code_: clean_udid()
_Avoid_: serial, identifier

**Slots**:
How many devices of a kind the developer account may register until the membership renews.
_Said_: used ones
_On screen_: N of 100 Apple TV slots used
_In code_: SLOTS
_Avoid_: quota, seats
