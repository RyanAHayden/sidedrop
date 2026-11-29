"""F44b: install a signed Apple TV app on an Apple TV paired with this server (Pair Apple TV, tvpair.py), from the Apps tab.

pymobiledevice3's `apps install --remotepairing` finds the TV with its own Bonjour browse, which binds UDP 5353 and fails beside
TrueNAS's avahi-daemon (see tvpair.py). So the child here does what that command does, finding the TV the way Pair Apple TV
does: a legacy-unicast query for _remotepairing._tcp (tvpair.browse), which every paired Apple TV advertises. The identifier a
TV advertises there is not the one its pairing record is named after: the record is matched by the TXT record's authTag, which
the TV derives from the altIRK kept in the record (pymobiledevice3's validate_auth_tag). The child then connects to that address
and port itself, opens pymobiledevice3's userspace tunnel (no root, no TUN device: the container runs as a plain user) and
installs the IPA with installation_proxy, printing its steps and progress for the page.

One install per Apple TV at a time; each runs in its own child process (pymobiledevice3 allows one userspace tunnel a process).
"""
import os, subprocess, sys, threading, time
from pathlib import Path

import tvpair

SERVICE = "_remotepairing._tcp.local"
INSTALL_TIMEOUT = 1800  # seconds the child may go without a word before it is stopped (a big app's upload prints nothing)


def answers(recs):
    """The devices in recs advertising _remotepairing._tcp: [{identifier, authTag, address, port}]."""
    out = []
    for inst in tvpair.instances(recs, SERVICE):
        key = inst.lower()
        srv = next((d for n, t, d in recs if n == key and t == tvpair.SRV), None)
        txt = next((d for n, t, d in recs if n == key and t == tvpair.TXT), None) or {}
        if not srv or not txt.get("identifier") or not txt.get("authTag"):
            continue
        host = srv[1].lower()
        addrs = [d for n, t, d in recs if n == host and t == tvpair.A] + \
                [d for n, t, d in recs if n == host and t == tvpair.AAAA and not d.lower().startswith("fe80")]
        if addrs:
            out.append({"identifier": txt["identifier"], "authTag": txt["authTag"], "address": addrs[0], "port": srv[0]})
    return out


def find_remotepairing(timeout=3.0):
    return answers(tvpair.browse(SERVICE, timeout))


def match(found, alt_irk):
    """The answer in found (from answers) that the Apple TV whose pairing record holds alt_irk sent, or None: its authTag is
    SipHash(altIRK, the advertised identifier), which only that TV can make and only a host paired with it can check."""
    from pymobiledevice3.remote.siphash import validate_auth_tag
    return next((a for a in found if validate_auth_tag(alt_irk, a["identifier"], a["authTag"])), None)


# --- the installs, one child process each ---

def child_cmd(identifier, ipa):
    """The child that installs (tests replace it with a fake one: it prints STEP lines, PROGRESS n, and INSTALLED once done)."""
    return [sys.executable, str(Path(__file__).resolve()), "install", identifier, str(ipa)]


STEPS = ("finding", "connecting", "sending", "installing")


class Install:
    """One install: state finding -> connecting -> installing (percent) -> installed, or failed (error)."""

    def __init__(self, data, tv, app, ipa):
        self.tv, self.app, self.state, self.percent, self.error, self.at = tv, app, "finding", None, None, time.time()
        self.data = data
        self.lines = []
        self.proc = subprocess.Popen(child_cmd(tv["identifier"], ipa), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, env=tvpair.child_env(data))
        threading.Thread(target=self.read, daemon=True).start()
        threading.Thread(target=self.watch, daemon=True).start()

    def running(self):
        return self.state in STEPS

    def watch(self):
        while self.proc.poll() is None:
            if time.time() - self.at > INSTALL_TIMEOUT:
                self.cancel(f"{self.tv['name']} didn't answer for 30 minutes, so the install stopped. Try again.")
                return  # poll() can stay None a moment after the kill while read() holds the wait
            time.sleep(0.5)

    def read(self):
        for line in self.proc.stdout:
            line = line.strip()
            self.at = time.time()
            if line.startswith("STEP ") and line[5:] in STEPS:
                self.state = line[5:]
            elif line.startswith("UDID ") and line[5:].strip():
                try:
                    tvpair.learn_udid(self.data, self.tv["identifier"], line[5:])
                except OSError as e:
                    print(f"keeping the UDID of {self.tv['name']} failed: {e}", flush=True)
            elif line.startswith("PROGRESS "):
                try:
                    self.percent, self.state = max(0, min(100, int(float(line[9:])))), "installing"
                except ValueError:
                    pass
            elif line:
                self.lines = (self.lines + [line])[-20:]
        code = self.proc.wait()
        if code == 0 and "INSTALLED" in self.lines:
            self.state, self.percent = "installed", 100
        elif self.state != "failed":
            self.error = self.error or failure(self.lines, self.tv["name"], self.app)
            self.state = "failed"
            print(f"installing {self.app} on {self.tv['name']} failed: {' | '.join(self.lines[-6:])}", flush=True)

    def cancel(self, why):
        if self.running() and self.proc.poll() is None:
            self.error, self.state = why, "failed"
            self.proc.kill()

    def view(self):
        return {"app": self.app, "tv": self.tv["name"], "state": self.state, "percent": self.percent, "error": self.error}


def failure(lines, name, app="this app"):
    """What went wrong, from the child's last lines, in words for the page."""
    text = " ".join(lines[-8:])
    if "MismatchedApplicationIdentifierEntitlement" in text:
        # the TV already has an app with this bundle ID from another signer, most often the App Store's (MuTube keeps
        # YouTube's bundle ID: seen on r/office/tv, 2026-11-28); installd won't replace it
        return f"{name} already has {app} from the App Store or another signer. Delete it on the Apple TV, then INSTALL again."
    if "NORECORD" in lines:
        return f"The server has no pairing record for {name}. Pair it again in Manage › Apple TVs › Pair Apple TV."
    if "NOTFOUND" in lines:
        return f"The server didn't find {name} on the network. Check that it is on, awake and on the same network as the server."
    for key, why in (("ApplicationVerificationFailed", "The Apple TV refused the app's signature. Check that it is registered under "
                      "Manage › Apple TVs, then wait for the app to be signed again."),
                     ("DeviceOSVersionTooLow", "The app needs a newer tvOS than this Apple TV has."),
                     ("PairingError", "The Apple TV refused this server's pairing. Pair it again in Manage › Apple TVs › Pair Apple TV."),
                     # pair-verify refused: pymobiledevice3 names the host by its hostname, so a container renamed since pairing
                     # (or a record from another machine) is turned away like this (seen on the NAS, 2026-11-28)
                     ("ConnectionTerminatedError", "The Apple TV refused this server's pairing. Pair it again in Manage › Apple TVs › Pair Apple TV."),
                     ("ConnectionRefused", f"The server couldn't reach {name}. Check that it is on and try again."),
                     ("TimeoutError", f"The server couldn't reach {name}. Check that it is on and try again."),
                     ("unreachable", f"The server couldn't reach {name}. Check that it is on and try again.")):
        if key.lower() in text.lower():
            return why
    tail = next((ln for ln in reversed(lines) if ln and not ln.startswith(("Traceback", "File ", "│", "╭", "╰", "^"))), "")
    return "The install didn't finish." + (f" ({tail[:200]})" if tail else "")


installs = {}  # {Apple TV identifier: its Install in progress or last finished}
lock = threading.Lock()


def start(data, tv, app, ipa):
    """Starts installing app (the signed IPA at ipa) on tv (from tvpair.paired). An Apple TV takes one install at a time:
    while one runs, that one is returned and nothing new starts."""
    with lock:
        if (i := installs.get(tv["identifier"])) and i.running():
            return i
        installs[tv["identifier"]] = Install(data, tv, app, ipa)
        return installs[tv["identifier"]]


def states():
    """{Apple TV identifier: {app, tv, state, percent, error}} for the Apps tab."""
    return {k: i.view() for k, i in list(installs.items())}


# --- the child process ---

def install_child(identifier, ipa):
    """Finds the paired Apple TV whose record is remote_<identifier>, then installs ipa on it. Prints STEP finding|connecting|
    installing, PROGRESS n (installation_proxy's PercentComplete), then INSTALLED; NORECORD or NOTFOUND (exit 2) when it can't."""
    import asyncio, plistlib
    from pymobiledevice3.common import get_home_folder
    from pymobiledevice3.remote import tunnel_service
    from pymobiledevice3.remote.userspace_tunnel import TunnelProvider, UserspaceRsdTunnel
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    print("STEP finding", flush=True)
    try:
        alt_irk = plistlib.loads((get_home_folder() / f"remote_{identifier}.plist").read_bytes()).get(tunnel_service.PEER_ALT_IRK_KEY)
    except (OSError, ValueError):
        alt_irk = None
    if not alt_irk:
        print("NORECORD", flush=True)
        sys.exit(2)
    tv = None
    for _ in range(3):  # a sleeping Apple TV may miss the first query
        if tv := match(find_remotepairing(), alt_irk):
            break
    if not tv:
        print("NOTFOUND", flush=True)
        sys.exit(2)
    print(f"found at {tv['address']}:{tv['port']}", flush=True)

    async def provider():
        print("STEP connecting", flush=True)
        return TunnelProvider(await tunnel_service.create_core_device_tunnel_service_using_remotepairing(
            identifier, tv["address"], tv["port"]))

    async def run():
        async with UserspaceRsdTunnel(provider_factory=provider) as rsd:
            if rsd.udid:  # B34: the parent keeps it for an Apple TV paired before its UDID was read (F47)
                print(f"UDID {rsd.udid}", flush=True)
            print("STEP sending", flush=True)  # the upload prints nothing; installation_proxy's PROGRESS lines follow it
            await InstallationProxyService(lockdown=rsd).install_from_local(
                Path(ipa), handler=lambda p, *a: print(f"PROGRESS {p}", flush=True))

    asyncio.run(run())
    print("INSTALLED", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "install":
        install_child(*sys.argv[2:])
    elif len(sys.argv) == 2 and sys.argv[1] == "find":
        for a in find_remotepairing():
            print(a)
    else:
        sys.exit("usage: tvinstall.py find | tvinstall.py install RECORD-IDENTIFIER IPA")
