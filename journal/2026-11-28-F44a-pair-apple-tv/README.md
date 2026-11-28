# F44a: Pair Apple TV

Status: done in code and tests. Pairing the office Apple TV from the live page waits on the follow-up task, plan id T2.

## What the container needs

Findings, all tested 2026-11-28 on the NAS (truenas, 192.168.0.3), on the same LAN as the office Apple TV (r/office/tv, 192.168.0.20).

- An Apple TV on Settings → Remotes and Devices → Remote App and Devices advertises _remotepairing-manual-pairing._tcp over Bonjour (mDNS). pymobiledevice3's `remote pair` finds it that way, then pairs over TCP to the advertised address and port. Paired TVs advertise _remotepairing._tcp all the time.
- Docker's bridge network gives no mDNS answers. A test query from a bridge container got nothing. From the host it got the office TV, an iPhone and another device. Multicast does not leave the bridge. So the container needs host networking (compose.yaml, network_mode: host). Macvlan would also work but was not chosen: it would cut the container off from the host and nginx-proxy-manager.
- Host networking alone is not enough for pymobiledevice3's own browse. It binds UDP 5353, and TrueNAS's avahi-daemon holds 5353 with disallow-other-stacks=yes (in /etc/avahi/avahi-daemon.conf, written by TrueNAS). The bind fails with "OSError: [Errno 98] Address already in use" (pymobiledevice3 11.66.1 in a --network host container).
- So SideDrop finds Apple TVs itself (tvpair.py, find_pairable). It sends one mDNS query from an ephemeral port ("legacy unicast", RFC 6762 6.7). Responders answer straight to that port, so nothing binds 5353. The TV's answer carries PTR, SRV, TXT, A and AAAA in one packet. tvpair asks once more for anything missing.
- IPv6 link-local is not needed. The TV advertises an IPv4 address (A record), and pairing over IPv4 works for pymobiledevice3 (F37 used 192.168.0.20). tvpair skips fe80:: addresses, since they need an interface scope.
- Pairing itself is plain TCP to the TV, which works from any network mode. Only finding needs the LAN.
- Port: with host networking there is no port mapping. On the NAS, host port 8080 is TrueNAS's nginx, so the app must listen on 30095. That is what nginx-proxy-manager proxies to (192.168.0.3:30095). The Dockerfile now takes PORT (default 8080), and compose.yaml passes PORT.
- The live TrueNAS app config (midclt call app.config sidedrop) is not the repo's compose.yaml. It has ports ["30095:8080"], env_file /mnt/SSD/sidedrop/.env, volumes /mnt/SSD/sidedrop/data:/data, and the NPM certs at /tls. It was not changed here. The running image ignores PORT and would bind 8080, which nginx holds, so switching before this lands would take the site down. The follow-up switches it after the deploy: network_mode host, PORT=30095, no ports.

## What was done

- tvpair.py (new module):
  - find_pairable: legacy-unicast mDNS for _remotepairing-manual-pairing._tcp.
  - Pairing: one at a time, in a child process (`python tvpair.py pair ID ADDRESS PORT`) that runs pymobiledevice3's RemotePairingManualPairingService. pymobiledevice3 asks the PIN with input(), so the child prints PIN? and reads the PIN from stdin.
  - The paired list is in data/tv-paired.json. The child gets XDG_DATA_HOME and HOME set to the data folder, so the pairing record lands in data/pymobiledevice3/remote_<identifier>.plist. That identifier is the one the TV advertises on the pairing screen (_remotepairing-manual-pairing._tcp), the one pymobiledevice3's `remote pair` names its record after too; tv-paired.json is keyed by it.
  - A watchdog thread stops the child after 5 minutes with no PIN, or 5 minutes after the PIN with no answer from the TV, whether or not the page is open.
  - The page shows only a pairing started while it is open (or still running), so a finished pairing doesn't reload it again and an old error doesn't come back (found by the spec review).
- Kept although the brief didn't name them: tvpair.py is its own module (the project's rule for a new area), tv-paired.json holds the paired TVs' names for the list (the pymobiledevice3 record has none), and PORT follows from host networking having no port mapping.
  - `python tvpair.py find` prints what it finds.
- app.py:
  - Manage → Apple TVs gets a "Pair Apple TV" row with "N paired".
  - The page /admin/apple-tvs/pair has Find Apple TVs, the list of TVs found, a PIN field once the TV shows its PIN, and the Paired list.
  - JSON routes: find.json, state.json, POST start and pin (admin and CSRF). Pair only takes a TV from the last Find.
- requirements.txt: pymobiledevice3==11.66.1.
- Dockerfile: copies tvpair.py; CMD runs through sh with PORT. One gunicorn worker (as before), since the pairing in progress is kept in memory.
- compose.yaml: network_mode host, PORT, and ports removed (host networking takes no port mapping).

## Tests

At the end of test_app.py:

- a hand-built mDNS answer is parsed (name, identifier, IPv4 chosen over link-local);
- the follow-up queries for missing records;
- pymobiledevice3 is stubbed by a fake child;
- friends get 403;
- Pair refuses a TV that is not from Find;
- a wrong PIN fails with the PIN message;
- the right PIN pairs, writes the record under the data folder and lists the TV;
- the 5-minute limit;
- Find's network error.

## Checked on the NAS (2026-11-28)

- Built the branch's image on the NAS and ran it as a throwaway container (--network host, PORT=30096, scratch data folder).
- The page answered.
- find.json answered {"tvs": [], "error": null}. The TV was not on the pairing screen.
- The same query for _remotepairing._tcp, from inside the container, found the office TV (192.168.0.20:49152) and two other devices.
- pymobiledevice3 imports in the image.
- The container, image and temp files were removed afterwards.

## Tried that failed

- pymobiledevice3 remote browse in a bridge container: empty lists.
- pymobiledevice3 remote browse in a --network host container on the NAS: Errno 98 on UDP 5353 (avahi).
- The legacy-unicast query from this desktop (omarchy-desktop) got no answers, probably its firewall. On the NAS it works.
- `pymobiledevice3 developer dvt screenshot --remotepairing` from the desktop, to see the TV before driving it to the pairing screen, hung for 90 s. The TV may have been asleep, so the real pairing was left to a person.

## For F44b (install)

pymobiledevice3's `apps install --remotepairing` browses _remotepairing._tcp with the same 5353 bind, so it fails on the NAS too. F44b should find the TV with tvpair's legacy-unicast query (service _remotepairing._tcp) and connect to its address and port itself, with the pairing records in the data folder (XDG_DATA_HOME). The identifier a TV advertises on _remotepairing._tcp differs from the one in the pairing record's file name. The desktop's record for the office TV is remote_E8365F53-…, while the TV advertises 0F8104F4-…. So matching a record to a TV is not by identifier alone. Check how pymobiledevice3 matches them (authTag).

## Not verified

- Pairing a real Apple TV from the page. No person was at the TV, and the TV has to be on Remote App and Devices with someone reading the PIN. The follow-up task (T2) does it after the live app switches to host networking.
- The live TrueNAS app with host networking. It was switched and checked by T2 (see the T2 section below).
- That the TV answers a legacy-unicast query for _remotepairing-manual-pairing._tcp while on the pairing screen. It was tested only for _remotepairing._tcp, which the same mDNSResponder answers. The manual-pairing service shows only on that screen.
- The wrong-PIN message: failure() takes a wrong PIN from pymobiledevice3's AssertionError in verify_server_proof (read in its source, 11.61.1 and 11.66.1); only the fake child was run.
- That real pymobiledevice3, run as tvpair's child, writes its record under data/pymobiledevice3 (from its source: XDG_DATA_HOME when ~/.pymobiledevice3 doesn't exist; HOME is the data folder too). Only the fake child was run.
- tvOS versions other than 26.5, and other Apple TV models.

## T2: live NAS switch (2026-11-28)

- Waited for the NAS's pull-deploy cron (deploy.sh, every 5 minutes) to build F44a (f449631); the image's CMD then took PORT. The old config still worked with it (ports 30095:8080, PORT defaulting to 8080).
- Then changed the TrueNAS custom app with `midclt call -j app.update sidedrop` to: network_mode host, environment PORT=30095, no ports; env_file /mnt/SSD/sidedrop/.env, image sidedrop:latest, pull_policy never, restart unless-stopped and both volumes (/mnt/SSD/sidedrop/data:/data, the NPM certs at /tls:ro) kept as they were.
- To roll back: app.update with the old config:

```json
{"services": {"sidedrop": {"env_file": "/mnt/SSD/sidedrop/.env", "image": "sidedrop:latest", "ports": ["30095:8080"], "pull_policy": "never", "restart": "unless-stopped", "volumes": ["/mnt/SSD/sidedrop/data:/data", "/mnt/.ix-apps/app_mounts/nginx-proxy-manager/certs:/tls:ro"]}}}
```

- Checked after the switch:
  - container running with HostConfig NetworkMode host and PORT=30095;
  - http://192.168.0.3:30095/ answers 200;
  - https://apps.hayde.in/ answers 200 through nginx-proxy-manager (from this desktop and from the NAS);
  - admin login through the proxy, then /admin/apple-tvs/pair answers 200, find.json answers {"error":null,"tvs":[]} in 3 s (no TV on the pairing screen), state.json {"state":"none"}.
- From inside the live container, the same legacy-unicast query for _remotepairing._tcp got answers from the office TV (192.168.0.20) and 192.168.0.194, so the live app reaches the LAN's mDNS.
- Pairing the office TV from the page needs a person at the TV (Remote App and Devices screen, read the PIN); asked for it through the run's Needs you. Result: pending (to be filled in below when the person answers).
