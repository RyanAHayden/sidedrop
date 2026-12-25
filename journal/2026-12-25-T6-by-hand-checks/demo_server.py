# T6: a local SideDrop with made-up demo data (the same kind docs/readme_shots.py builds), for the iOS Simulator's Safari.
# Usage: python demo_server.py REPO PORT PUBLIC_URL [--https]
import base64, datetime, os, plistlib, shutil, sys, tempfile, threading, time, zipfile
from pathlib import Path

ROOT, PORT, URL = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
for k in ("PASSWORD", "ADMIN_PASSWORD", "BUNDLE_ID", "ASC_KEY_ID", "ASC_ISSUER_ID", "P12_PASSWORD", "SECRET_KEY", "SIDEDROP_COMMIT",
          "SYNC_TOKEN", "PROFILE_CERT_DIR"):
    os.environ.pop(k, None)
tmp = Path(tempfile.mkdtemp(prefix="sidedrop-t6-"))
os.environ.update(DATA=str(tmp), PUBLIC_URL=URL, PASSWORD="demo-friends-pass", ADMIN_PASSWORD="demo-admin-pass", SECRET_KEY="d" * 32,
                  BUNDLE_ID="com.example.sideload", ASC_KEY_ID="DEMOKEY123", ASC_ISSUER_ID="00000000-0000-0000-0000-000000000000",
                  P12_PASSWORD="demo")
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
start, threading.Thread.start = threading.Thread.start, lambda self: None
import app as A
threading.Thread.start, A.SOURCES = start, []

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
now = datetime.datetime.now(datetime.timezone.utc)
subj = x509.Name([x509.NameAttribute(x509.oid.NameOID.COMMON_NAME, "Apple Distribution: Demo Developer (DEMO123456)"),
                  x509.NameAttribute(x509.oid.NameOID.ORGANIZATIONAL_UNIT_NAME, "DEMO123456")])
cert = (x509.CertificateBuilder().subject_name(subj).issuer_name(subj).public_key(key.public_key()).serial_number(7)
        .not_valid_before(now).not_valid_after(now + datetime.timedelta(days=330)).sign(key, hashes.SHA256()))
A.P12.write_bytes(pkcs12.serialize_key_and_certificates(b"demo", key, cert, None, serialization.BestAvailableEncryption(b"demo")))
A.ASC_KEY.write_text("demo, never used")
A.cert_status = A.cert_status_cached = lambda *a, **k: []
DEVICES = [{"id": "DEV1", "attributes": dict(name="Alex iPhone16,1", model="iPhone 15 Pro", udid="00008130-000DEMO0DEMO0002",
                                             status="ENABLED", addedDate="2026-12-01T00:00:00.000+0000", deviceClass="IPHONE")}]
A.asc = lambda method, path, **kw: {"data": DEVICES if path == "/devices" else []}
def regen():
    A.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": [d["attributes"]["udid"] for d in DEVICES],
                                          "ExpirationDate": now + datetime.timedelta(days=330),
                                          "Entitlements": {"application-identifier": "DEMO123456.com.example.sideload"}}))
A.regen_profile = regen
A.sign_ipa = lambda src, out: shutil.copyfile(src, out)
A.save_json(A.DEVICES, {"at": time.time(), "data": DEVICES})
regen()
A.APPS.mkdir()
MORE = [(f"Demo{i:02d}", f"com.example.demo{i}", "1.0") for i in range(int(os.environ.get("T6_MORE_APPS", "0")))]
for name, bid, ver in [("Notepad", "com.example.notepad", "3.1"), ("Trailhead", "com.example.trailhead", "5.0")] + MORE:
    with zipfile.ZipFile(A.APPS / f"{name}.ipa", "w") as z:
        z.writestr(f"Payload/{name}.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": bid, "CFBundleVersion": ver,
                                                                       "CFBundleShortVersionString": ver, "CFBundleName": name}))
    (A.APPS / f".{name}.date").write_text(datetime.date.today().isoformat())
A.FILES.mkdir()
(A.FILES / "Setup guide.pdf").write_bytes(b"%PDF-1.4 demo\n" * 1000)
(A.FILES / "Trailhead maps (Alps).zip").write_bytes(b"\0" * 200_000)
t = time.time()
A.save_json(A.INVITES, {"demoUsedInvite0001": {"name": "Sam", "made": t - 3 * 86400, "exp": t + 4 * 86400,
                                              "udid": DEVICES[0]["attributes"]["udid"], "device": "iPhone 15 Pro", "used": t - 2 * 86400}})
print("DATA", tmp, flush=True)
ssl = "adhoc" if "--https" in sys.argv else None
A.app.run("127.0.0.1", PORT, threaded=True, ssl_context=ssl)
