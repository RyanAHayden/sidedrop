"""F44a: pair Apple TVs with this server, so it can later install apps on them (pymobiledevice3, no Mac).

An Apple TV on Settings > Remotes and Devices > Remote App and Devices advertises _remotepairing-manual-pairing._tcp over
Bonjour. find_pairable() asks for it with a one-shot mDNS query sent from an ephemeral port (RFC 6762 6.7 "legacy unicast"):
the answers come back to that port, so nothing binds UDP 5353. pymobiledevice3's own browse binds 5353, which fails beside
an avahi-daemon that keeps the port to itself (TrueNAS: disallow-other-stacks=yes). The query has to leave on the LAN, so
the container needs host networking (compose.yaml network_mode: host): from Docker's bridge network no answer comes back.

Pairing runs pymobiledevice3 in a child process (python tvpair.py pair ID ADDRESS PORT): pymobiledevice3 asks for the PIN
with input(), so the child prints PIN? and reads the PIN the admin types on the page from its stdin. The pairing record
pymobiledevice3 writes goes to DATA/pymobiledevice3 (XDG_DATA_HOME=DATA); the Apple TVs paired are listed in
DATA/tv-paired.json.
"""
import json, os, random, socket, struct, subprocess, sys, threading, time
from pathlib import Path

SERVICE = "_remotepairing-manual-pairing._tcp.local"
MDNS = ("224.0.0.251", 5353)
PTR, A, TXT, AAAA, SRV = 12, 1, 16, 28, 33
PAIR_TIMEOUT = 300  # seconds a pairing may wait for the PIN before it is given up
UDID_TIMEOUT = 90  # F47: seconds the child may take to read the UDID of a TV it just paired with

# F47: app.py sets this to register(tv, udid) -> (state, words): state "registered", "waiting" or "failed", words for the pair
# page. It is called once a pairing ends with the TV's UDID (None when the child couldn't read it).
register = None


# --- the mDNS query (legacy unicast) ---

def dns_query(questions):
    """A DNS query packet asking each (name, type) in questions."""
    pkt = struct.pack(">HHHHHH", random.randrange(1, 65535), 0, len(questions), 0, 0, 0)
    for name, qtype in questions:
        pkt += b"".join(bytes([len(p)]) + p.encode() for p in name.split(".") if p) + b"\0" + struct.pack(">HH", qtype, 1)
    return pkt


def read_name(pkt, i):
    """The name at offset i (following compression pointers), and the offset after it."""
    labels, end = [], None
    for _ in range(128):
        n = pkt[i]
        if n == 0:
            i += 1
            break
        if n & 0xC0 == 0xC0:
            end = end or i + 2
            i = ((n & 0x3F) << 8) | pkt[i + 1]
            continue
        labels.append(pkt[i + 1:i + 1 + n].decode("utf-8", "replace"))
        i += 1 + n
    return ".".join(labels), end or i


def dns_records(pkt):
    """Every resource record in a DNS answer packet: (name, type, data); data is the target name (PTR), (port, target) (SRV),
    {key: value} (TXT), the address (A, AAAA) or None. A packet that doesn't parse gives what was read before the break."""
    out = []
    try:
        _, flags, qd, an, ns, ar = struct.unpack(">HHHHHH", pkt[:12])
        if not flags & 0x8000:
            return out
        i = 12
        for _ in range(qd):
            i = read_name(pkt, i)[1] + 4
        for _ in range(an + ns + ar):
            name, i = read_name(pkt, i)
            rtype, _, _, rdlen = struct.unpack(">HHIH", pkt[i:i + 10])
            i += 10
            rd, data = pkt[i:i + rdlen], None
            if rtype == PTR:
                data = read_name(pkt, i)[0]
            elif rtype == SRV:
                data = (struct.unpack(">H", rd[4:6])[0], read_name(pkt, i + 6)[0])
            elif rtype == TXT:
                data, j = {}, 0
                while j < len(rd):
                    s = rd[j + 1:j + 1 + rd[j]].decode("utf-8", "replace")
                    j += 1 + rd[j]
                    k, _, v = s.partition("=")
                    data[k] = v
            elif rtype == A and rdlen == 4:
                data = socket.inet_ntop(socket.AF_INET, rd)
            elif rtype == AAAA and rdlen == 16:
                data = socket.inet_ntop(socket.AF_INET6, rd)
            out.append((name.lower(), rtype, data))
            i += rdlen
    except (IndexError, struct.error, UnicodeError):
        pass
    return out


def find_pairable(timeout=3.0):
    """The Apple TVs offering pairing now: [{name, identifier, address, port}], by name."""
    return pairable(browse(SERVICE, timeout))


def browse(service, timeout=3.0):
    """Every record answered for service (a legacy-unicast query): asks once, then once more for the records of an answer
    that left some out (an SRV, TXT or address), and listens until timeout. F44b asks for _remotepairing._tcp with it."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        s.bind(("0.0.0.0", 0))  # not 5353: the answers come back to this port (legacy unicast)
        s.sendto(dns_query([(service, PTR)]), MDNS)
        recs, asked, end = [], False, time.monotonic() + timeout
        while (left := end - time.monotonic()) > 0:
            s.settimeout(min(left, 0.25))
            try:
                recs += dns_records(s.recvfrom(9000)[0])
            except socket.timeout:
                pass
            if not asked and time.monotonic() > end - timeout / 2:
                asked = True
                if missing := missing_questions(recs, service):
                    s.sendto(dns_query(missing), MDNS)
        return recs
    finally:
        s.close()


def instances(recs, service=SERVICE):
    return sorted({d for n, t, d in recs if t == PTR and n == service.lower() and d})


def missing_questions(recs, service=SERVICE):
    """Queries for what the answers so far leave out: an instance's SRV and TXT, an SRV target's address."""
    have = {(n, t) for n, t, _ in recs}
    qs = [(i, t) for i in instances(recs, service) for t in (SRV, TXT) if (i.lower(), t) not in have]
    qs += [(d[1], A) for n, t, d in recs if t == SRV and (d[1].lower(), A) not in have]
    return qs


def pairable(recs):
    out = {}
    for inst in instances(recs):
        key = inst.lower()
        srv = next((d for n, t, d in recs if n == key and t == SRV), None)
        txt = next((d for n, t, d in recs if n == key and t == TXT), None) or {}
        if not srv or not txt.get("identifier"):
            continue
        host = srv[1].lower()
        addrs = [d for n, t, d in recs if n == host and t == A] + \
                [d for n, t, d in recs if n == host and t == AAAA and not d.lower().startswith("fe80")]  # link-local needs a scope
        if addrs:
            name = txt.get("name") or inst.split("." + SERVICE.split(".")[0])[0]
            out[txt["identifier"]] = {"name": name, "identifier": txt["identifier"], "address": addrs[0], "port": srv[0]}
    return sorted(out.values(), key=lambda d: d["name"].lower())


# --- pairing, one at a time, in a child process ---

def child_cmd(identifier, address, port):
    """The child that pairs (tests replace it with a fake one: it must print PIN?, read a line, and exit 0 once paired)."""
    return [sys.executable, str(Path(__file__).resolve()), "pair", identifier, address, str(port)]


def child_env(data):
    """pymobiledevice3 keeps its pairing records in $XDG_DATA_HOME/pymobiledevice3 (or ~/.pymobiledevice3 when that exists):
    both point into the data folder, so the records outlive the container."""
    return {**os.environ, "XDG_DATA_HOME": str(data), "HOME": str(data), "PYTHONUNBUFFERED": "1"}


class Pairing:
    """The one pairing in progress: state starting -> pin (the TV shows a PIN) -> pairing -> registering (F47: paired; the child
    reads its UDID, then it is registered with Apple) -> paired (reg: what registering gave), or failed (error)."""

    def __init__(self, data, tv):
        self.data, self.tv, self.state, self.error, self.at = Path(data), tv, "starting", None, time.time()
        self.lines, self.reg = [], None
        self.proc = subprocess.Popen(child_cmd(tv["identifier"], tv["address"], tv["port"]), stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=child_env(self.data))
        threading.Thread(target=self.read, daemon=True).start()
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        """Stops a child that waits too long: for the TV or the PIN (PAIR_TIMEOUT from the start), or pairing after the PIN
        (PAIR_TIMEOUT from the PIN), whether or not anyone is looking at the page."""
        while self.proc.poll() is None:
            if time.time() - self.at > PAIR_TIMEOUT:
                if self.state == "registering":  # paired already: only the UDID read is stopped, read() finishes the pairing
                    self.cancel()
                    return
                self.cancel("No PIN came in 5 minutes, so pairing stopped. Try again." if self.state in ("starting", "pin")
                            else "The Apple TV didn't finish pairing in 5 minutes. Try again.")
                return  # F44b: poll() can stay None after the kill (read() holds the wait), and a second cancel overwrote the error
            time.sleep(0.5)

    def read(self):
        for line in self.proc.stdout:
            line = line.strip()
            if line == "PIN?":
                self.state = "pin"
            elif line:
                self.lines = (self.lines + [line])[-20:]
                if line == "PAIRED" and self.state != "failed":
                    self.state, self.at = "registering", time.time()
        code = self.proc.wait()
        if "PAIRED" in self.lines and self.state != "failed":  # F47: the record is saved before PAIRED, whatever the UDID read did
            self.finish(udid_from(self.lines))
        elif self.state != "failed":
            self.error = self.error or failure(self.lines)
            self.state = "failed"

    def finish(self, udid):
        """F47: the pairing is done: registers the TV with Apple by its UDID (register, set by app.py) and keeps both."""
        self.state = "registering"
        udid = udid or next((t.get("udid") for t in paired(self.data) if t["identifier"] == self.tv["identifier"]), None)  # paired before
        if not udid:
            print(f"pairing {self.tv['name']}: no UDID read: {' | '.join(self.lines[-6:])}", flush=True)
        try:
            reg = register(self.tv, udid) if register else None
        except Exception as e:  # the pairing stands; the page says what registering said
            print(f"registering paired {self.tv['name']} failed: {e}", flush=True)
            reg = ("failed", f"Apple didn't register it: {str(e)[:200]}")
        self.reg = {"state": reg[0], "words": reg[1]} if reg else None
        save_paired(self.data, {**self.tv, "udid": udid, **({"reg": self.reg} if self.reg else {})})
        self.state = "paired"

    def pin(self, pin):
        if self.state != "pin":
            return False
        self.state, self.at = "pairing", time.time()
        try:
            self.proc.stdin.write(pin + "\n")
            self.proc.stdin.flush()
        except OSError:
            pass
        return True

    def cancel(self, why=None):
        if self.proc.poll() is None:
            if self.state != "registering":  # F47: paired already: read() still keeps and registers it
                self.error, self.state = why, "failed"
            self.proc.kill()

    def view(self):
        return {"state": self.state, "name": self.tv["name"], "error": self.error, "reg": self.reg}


def udid_from(lines):
    """The UDID the child printed (UDID <udid>), or None."""
    return next((ln[5:].strip() for ln in reversed(lines) if ln.startswith("UDID ") and ln[5:].strip()), None)


def failure(lines):
    """What went wrong, from the child's last lines, in words for the page."""
    text = " ".join(lines[-6:])
    if "verify_server_proof" in text or "AssertionError" in text:
        return "The Apple TV didn't take that PIN. Try again, and type the PIN it shows then."
    if "BACKOFF" in text or "backoff" in text.lower():
        return "The Apple TV wants a short wait after a wrong PIN. Try again in a minute."
    if "ConnectionRefused" in text or "TimeoutError" in text or "OSError" in text or "unreachable" in text.lower():
        return "The server couldn't reach the Apple TV. Keep it on Remote App and Devices and try again."
    tail = next((ln for ln in reversed(lines) if ln and not ln.startswith(("PIN?", "Traceback", "File ", "│", "╭", "╰"))), "")
    return "Pairing didn't finish." + (f" ({tail[:200]})" if tail else "")


current = {}  # {"p": the Pairing in progress or last finished}
lock = threading.Lock()


def start(data, tv):
    """Starts pairing with tv (from find_pairable), stopping one still running."""
    with lock:
        if p := current.get("p"):
            p.cancel()
        current["p"] = Pairing(data, tv)
        return current["p"]


def state():
    p = current.get("p")
    return p.view() if p else {"state": "none", "name": None, "error": None, "reg": None}


def send_pin(pin):
    p = current.get("p")
    return bool(p) and p.pin(pin)


def paired_file(data):
    return Path(data) / "tv-paired.json"


def paired(data):
    """The Apple TVs paired with this server: [{name, identifier, address, port, at}], by name."""
    try:
        d = json.loads(paired_file(data).read_text())
    except (OSError, ValueError):
        d = {}
    return sorted(d.values(), key=lambda t: t["name"].lower())


def save_paired(data, tv):
    with lock:
        f = paired_file(data)
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            d = {}
        d[tv["identifier"]] = {**tv, "at": int(time.time())}
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1))
        tmp.replace(f)


def learn_udid(data, identifier, udid):
    """B34: keeps the UDID the server read on a later connection (INSTALL) for an Apple TV paired before F47, whose entry has
    none, so the Paired list can say where it is at Apple. True when the entry changed."""
    udid = (udid or "").strip()
    with lock:
        f = paired_file(data)
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            return False
        t = d.get(identifier)
        if not udid or not t or t.get("udid") == udid:
            return False
        t["udid"] = udid
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1))
        tmp.replace(f)
        return True


# --- the child process ---

def pair_child(identifier, address, port):
    """Pairs with pymobiledevice3, asking the parent for the PIN on stdout and reading it from stdin. Prints PAIRED once done."""
    import asyncio, builtins
    from pymobiledevice3.exceptions import RemotePairingCompletedError
    from pymobiledevice3.remote.tunnel_service import RemotePairingManualPairingService

    def ask(prompt=""):
        print("PIN?", flush=True)
        return sys.stdin.readline().strip()

    builtins.input = ask  # pymobiledevice3 asks for the Apple TV's PIN with input()

    async def run():
        service = RemotePairingManualPairingService(identifier, address, int(port))
        await service.open_stream()
        async with service:
            try:
                await service.connect(autopair=True)
            except RemotePairingCompletedError:  # the Apple TV closes the connection once paired; the record is saved
                pass
        return service

    service = asyncio.run(run())
    keep_host_identifier(service.pair_record_path, service.identifier)
    print("PAIRED", flush=True)
    try:  # F47: the UDID, for registering the TV with Apple; the pairing stands without it
        print(f"UDID {read_udid(identifier)}", flush=True)
    except BaseException as e:
        print(f"NOUDID {type(e).__name__}: {e}"[:300], flush=True)


def read_udid(identifier):
    """F47: the UniqueDeviceID of the Apple TV just paired (record remote_<identifier>), over the new pairing: the TV is found on
    _remotepairing._tcp as INSTALL finds it (tvinstall.py), and RemoteXPC's handshake in the tunnel carries the UDID."""
    import asyncio, plistlib
    import tvinstall
    from pymobiledevice3.common import get_home_folder
    from pymobiledevice3.remote import tunnel_service
    from pymobiledevice3.remote.userspace_tunnel import TunnelProvider, UserspaceRsdTunnel

    alt_irk = plistlib.loads((get_home_folder() / f"remote_{identifier}.plist").read_bytes()).get(tunnel_service.PEER_ALT_IRK_KEY)
    tv = None
    for _ in range(5):  # the TV may take a moment to advertise _remotepairing._tcp after pairing
        if tv := tvinstall.match(tvinstall.find_remotepairing(), alt_irk):
            break
    if not tv:
        raise LookupError("the Apple TV isn't on _remotepairing._tcp")

    async def provider():
        return TunnelProvider(await tunnel_service.create_core_device_tunnel_service_using_remotepairing(
            identifier, tv["address"], tv["port"]))

    async def run():
        async with UserspaceRsdTunnel(provider_factory=provider) as rsd:
            return rsd.udid or await rsd.get_value(key="UniqueDeviceID")  # lockdown's answer, should the handshake lack it

    return asyncio.run(asyncio.wait_for(run(), UDID_TIMEOUT))


def keep_host_identifier(record, host_id):
    """pymobiledevice3 names this host by a uuid3 of its hostname at pair-verify unless the record has host_identifier, and its
    manual pairing doesn't store one: write the id the Apple TV paired with, so a new container hostname is still recognised."""
    import plistlib
    record = Path(record)
    d = plistlib.loads(record.read_bytes())
    if d.get("host_identifier"):
        return d["host_identifier"]
    d["host_identifier"] = host_id
    tmp = record.with_suffix(".tmp")
    tmp.write_bytes(plistlib.dumps(d))
    tmp.replace(record)
    return host_id


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "pair":
        pair_child(*sys.argv[2:])
    elif len(sys.argv) == 2 and sys.argv[1] == "find":
        print(json.dumps(find_pairable(), indent=1))
    else:
        sys.exit("usage: tvpair.py find | tvpair.py pair IDENTIFIER ADDRESS PORT")
