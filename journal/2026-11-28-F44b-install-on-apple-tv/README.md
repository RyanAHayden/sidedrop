# F44b: Install on Apple TV

Status: done in code and tests. A real install on the office Apple TV was done from the NAS with tvinstall's child, not yet from the live page. The live app isn't on host networking and the TV isn't paired with the server yet; follow-up T2 does that.

## What was done

- tvinstall.py (new module):
  - find_remotepairing(): legacy-unicast mDNS query for _remotepairing._tcp, through tvpair.browse. tvpair's find loop was split out into browse(service), so both modules share it.
  - answers() parses identifier, authTag, address and port.
  - match(found, alt_irk) picks the answer whose authTag = SipHash(altIRK from the pairing record, advertised identifier), as pymobiledevice3's validate_auth_tag does. The identifier a TV advertises differs from its record's file name, so the identifier alone can't match.
  - The install runs in a child process (`python tvinstall.py install RECORD-ID IPA`), with XDG_DATA_HOME and HOME set to the data folder (tvpair.child_env). So it reads data/pymobiledevice3/remote_<id>.plist.
  - The child connects to the found address and port itself (create_core_device_tunnel_service_using_remotepairing). It opens pymobiledevice3's UserspaceRsdTunnel, which needs no root and no TUN device (the image runs as uid 568), and installs with InstallationProxyService.install_from_local.
  - The child prints STEP finding, connecting or sending (the upload, which reports no percent); PROGRESS n (installing); INSTALLED; or NORECORD or NOTFOUND.
  - The parent keeps one Install per Apple TV. A second tap while one runs starts nothing. It stops a child that is silent for 30 minutes (was 10; the spec review pointed out a big upload prints nothing), and turns the last lines into a message: no record, not found, signature refused, pairing refused, or can't reach.
- app.py, the Apps tab's Apple TV section:
  - For the admin, an INSTALL row per Apple TV paired with the server, under each Apple TV app. The row is hidden while the app is Signing….
  - It shows Finding…, Connecting…, Sending the app…, Installing… N%, Installed., or the error. It polls every second.
  - Routes: POST /tv-install (admin and CSRF; only a signed tvOS app and a paired TV) and GET /tv-install/state.json (admin).
  - The copy-a-command rows (pymobiledevice3 and devicectl commands with COPY) are gone.
  - Download IPA stays for everyone. A footer says to use it for an Apple TV the server can't reach, such as a friend's in another house.
  - Friends see Download IPA only.
- Dockerfile copies tvinstall.py.
- Fixed a flaky F44a test. It also failed on main, in 2 of 3 runs. After Pairing.watch killed the child, poll() could still return None while the reader thread held Popen's wait lock. So cancel() ran a second time with state "failed", and overwrote "No PIN came" with "didn't finish pairing". watch now returns after its cancel. tvinstall's cancel only acts on a running install.

## Tests

At the end of test_app.py:

- the _remotepairing._tcp answer is parsed;
- the authTag match picks the right record and refuses another altIRK;
- the admin sees an INSTALL row per app per paired TV; friends don't see it and get 403;
- a bad app, a bad TV or a bad CSRF token is refused;
- a fake child installs (steps, 100%);
- one install per TV at a time;
- a missing record gives its message;
- the 30-minute silence limit;
- the failure messages.

## Checked on the NAS (truenas, 2026-11-28)

- A tiny tvOS app (HelloTV, com.ryha.sideload.tvspike) was built on the MacBook (ssh mba). It needs DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer, because xcode-select points at CommandLineTools.
- It was signed with zsign inside the live container's /tmp, with the live cert and the tvos-adhoc profile (which holds r/office/tv). Nothing was written to its data folder.
- In a throwaway python:3.13-slim container with --network host, run as uid 568 (setpriv), with pymobiledevice3 11.66.1 and a copy of this desktop's pairing record for the office TV:
  - `tvinstall.py find` listed the office TV (192.168.0.20:49152) and one other device;
  - `tvinstall.py install` (before the sending step was named; it then said installing) printed STEP finding, connecting and installing, PROGRESS 5 to 100, then INSTALLED.
- `pymobiledevice3 apps query --remotepairing com.ryha.sideload.tvspike` from the desktop showed the app installed, ProfileValidated true, signer Apple Distribution (S8NFX3A2LT).
- Then the app was uninstalled (the query returns {}). The NAS scratch folder (with the record copy), the image and the MacBook build folder were deleted.

## Tried that failed

- First NAS run: the NAS's /tmp is mounted noexec, so pip packages installed there couldn't load (psutil .so "failed to map segment"). The packages were installed inside the container instead.
- Second run: found and matched the TV, then ConnectionTerminatedError at pair-verify. pymobiledevice3 names the host by uuid3 of its hostname (generate_host_id), unless the record has host_identifier. The record was paired from omarchy-desktop, and the container's hostname was truenas. Adding host_identifier (the desktop's host id) to the scratch copy of the record fixed it.
  - Consequence: a pairing made by the server works only while the container keeps the hostname it paired under. With host networking, that is the NAS's hostname.
  - tvinstall maps ConnectionTerminatedError to "Pair it again".
  - A follow-up is filed to store host_identifier in the record at pairing time (B33).
- tvinstall.py find from this desktop gets no answers (its firewall, as in F44a).

## Not verified

- The INSTALL button on the live page, end to end. The live app isn't on host networking, and the TV isn't paired with the server (T2).
- The page's JavaScript (polling, progress text) was checked only by the tests' HTML asserts, not in a browser.
- A large app. Only a 125 KB app was installed. The upload prints no PROGRESS lines (the page says Sending the app… with no percent), so the 30-minute silence limit assumes a big app uploads within that.
- The admin sees INSTALL only for Apple TVs in the tvOS profile's list being non-empty (the section shows when an Apple TV is registered and enabled); a paired TV that isn't registered can't run the signed app anyway.
- The installed path calls pymobiledevice3's pieces (userspace tunnel, installation_proxy) instead of its `apps install --remotepairing` command, whose own Bonjour browse fails on the NAS (see F44a).
- The wording of failures other than ConnectionTerminatedError against a real TV. ApplicationVerificationFailed and the others come from reading pymobiledevice3's source; they were not seen on a TV.
- tvOS versions other than 26.5.
