"""Run: python test_app.py  (no network; App Store Connect and zsign are stubbed)."""
import os, plistlib, re, tempfile, time, zipfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

tmp = Path(tempfile.mkdtemp())
os.environ.update(DATA=str(tmp), PASSWORD="hunter2-but-longer", PUBLIC_URL="https://x.test", SECRET_KEY="k" * 32,
                  BUNDLE_ID="com.me.*", ADMIN_PASSWORD="admin-pass-also-long")
import threading
start, threading.Thread.start = threading.Thread.start, lambda self: None  # no background source sync in tests
import app as A
threading.Thread.start, A.SOURCES = start, []

(tmp / "apps").mkdir()
with zipfile.ZipFile(tmp / "apps" / "Demo.ipa", "w") as z:
    z.writestr("Payload/Demo.app/Info.plist", plistlib.dumps(
        {"CFBundleIdentifier": "com.me.demo", "CFBundleVersion": "7", "CFBundleShortVersionString": "1.2", "CFBundleName": "Demo"}, fmt=plistlib.FMT_BINARY))

calls = []
def fake_regen():
    # real profiles are CMS-wrapped plists; junk bytes around it exercise embedded_plist
    A.PROFILE.write_bytes(b"\x30\x82junk" + plistlib.dumps({"ProvisionedDevices": [u for u, _ in calls], "Entitlements": {
        "application-identifier": "TEAM.com.me.*", "com.apple.developer.team-identifier": "TEAM",
        "keychain-access-groups": ["TEAM.*"], "get-task-allow": False}}) + b"\x00tail")
def fake_asc(method, path, **kw):
    return {"data": []}
signed_ents = []
def fake_run(cmd, **kw):
    assert "--rm_watch" in cmd  # no watch is ever in the profile
    signed_ents.append(plistlib.loads(Path(cmd[cmd.index("-e") + 1]).read_bytes()))
    Path(cmd[cmd.index("-o") + 1]).write_bytes((tmp / "apps" / "Demo.ipa").read_bytes())
A.regen_profile, A.asc, A.subprocess.run = fake_regen, fake_asc, fake_run
orig_register = A.register
A.register = lambda u, n, **kw: (calls.append((u, n)), orig_register(u, n, **kw))
def bg_idle(m):
    """B17: waits (10s at most) for the re-sign a registration started in the background."""
    deadline = time.monotonic() + 10
    while m.resign_bg["running"] and time.monotonic() < deadline: threading.Event().wait(.01)
    assert not m.resign_bg["running"], "the background resign never finished"

c = A.app.test_client()
path_qs = lambda url: (lambda s: f"{s.path}?{s.query}")(urlsplit(url))
# B2: POST /enroll answers 303 to a signed GET link that serves the profile (Safari refetches downloads with GET)
enroll = lambda cl, **d: cl.get(path_qs(cl.post("/enroll", data=d).location)).data

# login gate
assert b"Password" in c.get("/").data and b"The friend who sent you the link has the password." in c.get("/").data
assert c.post("/enroll").status_code == 403
A.time.sleep = lambda s: None
assert "err=1" in c.post("/login", data={"password": "nope"}).location
c.post("/login", data={"password": "hunter2-but-longer"})
assert b"Register iPhone" in c.get("/").data

# shareable link logs in and strips the password from the URL
link = A.app.test_client()
r = link.get("/?password=hunter2-but-longer")
assert r.status_code == 302 and r.location == "/?go=setup" and b"Register iPhone" in link.get("/").data  # F30: a setup link
assert "err=1" in A.app.test_client().get("/?password=wrong").location

# enrollment profile points at a signed /udid URL
r = c.post("/enroll", data={"name": "Sam <script>"})
assert r.status_code == 303 and "/enroll/profile/Sam%20script?e=" in r.location, r.location
g = c.get(path_qs(r.location)); assert g.status_code == 200 and g.content_type == "application/x-apple-aspen-config"
assert A.app.test_client().get(path_qs(r.location)).status_code == 200  # no session needed: the signature is the auth
assert c.get(path_qs(r.location)).status_code == 200  # fetched twice: still fine
assert c.get(path_qs(r.location).replace("&s=", "&s=0")).status_code == 403
assert c.get("/enroll").status_code == 302
prof = plistlib.loads(g.data)
url = prof["PayloadContent"]["URL"]
assert "/udid/Sam%20script?" in url, url
# F17: what the Settings app shows says SideDrop; the identifier installed phones carry stays sidedrop.udid
assert (prof["PayloadDisplayName"], prof["PayloadOrganization"], prof["PayloadIdentifier"]) == ("SideDrop device registration", "SideDrop", "sidedrop.udid")

# with a cert dir set, the profile comes back CMS-signed with the whole chain attached
import datetime
from cryptography import x509 as X
from cryptography.hazmat.primitives import hashes as H, serialization as S
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import pkcs7 as P7
k = ec.generate_private_key(ec.SECP256R1()); n = X.Name([X.NameAttribute(X.oid.NameOID.COMMON_NAME, "x.test")])
now = datetime.datetime.now(datetime.timezone.utc)
crt = X.CertificateBuilder().subject_name(n).issuer_name(n).public_key(k.public_key()).serial_number(1) \
    .not_valid_before(now).not_valid_after(now + datetime.timedelta(days=1)).sign(k, H.SHA256())
cd = tmp / "tls"; cd.mkdir()
(cd / "fullchain.pem").write_bytes(crt.public_bytes(S.Encoding.PEM) * 2)  # leaf + "intermediate"
(cd / "privkey.pem").write_bytes(k.private_bytes(S.Encoding.PEM, S.PrivateFormat.PKCS8, S.NoEncryption()))
A.PROFILE_CERT_DIR = str(cd)
der = enroll(c, name="Sam")
assert der[:1] == b"\x30" and A.embedded_plist(der)["PayloadType"] == "Profile Service"
assert len(P7.load_der_pkcs7_certificates(der)) == 2
A.PROFILE_CERT_DIR = ""

# iOS posts a CMS-signed plist; we register + regen + sign, then 301 back
body = b"\x30\x80" + plistlib.dumps({"UDID": "00008130-AAAA", "PRODUCT": "iPhone16,1"}) + b"\x00sig"
r = A.app.test_client().post(path_qs(url), data=body)  # no cookie, like iOS
bg_idle(A)  # B17: the signing runs after the 301; the checks below read what it signed
assert r.status_code == 301 and r.location.endswith("/?enrolled=" + A.device_token("00008130-AAAA"))
assert calls == [("00008130-AAAA", "Sam script iPhone16,1")]
# landing back in Safari sets a device cookie (checked against the profile, survives sign-out); forged tokens do nothing
html = c.get("/").data
assert b"Set up this iPhone" in html and b"/static/sdp1.jpg" in html and b'href="itms-services' not in html and b"id=ifzb " not in html  # apps locked until registered
# Apps header: welcome, GitHub | iFizBox, then Help (F26: no About) and the setup tile, which folds the SDP + Register steps behind it
assert b"just under your name" in html and b"<b>Install</b> in the top-right corner" in html and b"VPN &amp; Device Management" in html  # R1: where each tap is
assert b"Welcome to SideDrop" in html and b"<title>SideDrop</title>" in html and b"<h1 id=navT>SideDrop</h1>" in html and b"Ryan Hayden (Fizlo)</a>" in html and b'<a class=tile href="https://ifizbox.com" target=_blank rel=noopener>' in html and b"go('ifizbox')" not in html and b"id=setupT" in html and b"<div id=setup hidden>" in html
# F26: the About alert, its nav button and its tiles are gone; Help is a pushed page
assert b"About" not in html and b"id=about" not in html and b"aboutT" not in html and b'<a class=tile href=/help onclick="return helpOpen(null,this)">' in html
# F17: the SideDrop name and what it's for, in the head, the header, the register step and Help; no lowercase name a person sees
assert html.count(b"Share an Apple developer account with friends and sideload apps.") == 2 and b"og:site_name content=SideDrop" in html
assert b"with a friend's Apple developer account.</p>" in html
assert b"adds your iPhone to the shared developer account" in html
assert b"sidedrop" not in re.sub(rb"sidedrop\.udid|/static/[\w.]+|href=\"https://github\.com/RyanAHayden/sidedrop\"", b"", html), re.findall(rb".{40}sidedrop.{40}", html)
assert b">Help</a>" in html and b'class="tile reg"' not in html
# B13: the GitHub tile opens the repo; the byline still opens the profile
assert b'<a class=tile href="https://github.com/RyanAHayden/sidedrop">' in html and b'<a href="https://github.com/RyanAHayden">Ryan Hayden (Fizlo)</a>' in html
# F22: no Changes tab and no signing your own IPA: nothing links to them, and Help points to iFizBox instead
for gone in (b"#changes", b"'changes'", b"t-changes", b">Changes<", b"/sign", b"getElementById('sign')", b"Sign IPA", b"Sign your own IPA", b"Choose .ipa File", b"name=ipa"):
    assert gone not in html, gone
hp = c.get("/help").data
assert b"for your own IPAs and other sources, use <a href=/#ifizbox" in hp and b"signed with a friend's developer certificate" in hp
assert b"sidedrop" not in re.sub(rb"sidedrop\.udid|/static/[\w.]+", b"", hp), re.findall(rb".{40}sidedrop.{40}", hp)
assert b'href="itms-services' not in c.get("/?enrolled=1").data and b'href="itms-services' not in c.get("/?enrolled=00008130-AAAA.x").data
html = c.get(r.location.replace("https://x.test", ""), base_url="https://localhost").data
assert b"Every app on the Apps tab can install on this iPhone." in html and b"href=/admin data-push>" not in html and b"/static/sdp1.jpg" not in html  # Manage is the admin's only; F26: SDP only in Help
assert b"id=sManage" not in html and b"<div>Manage</div>" not in html  # F26: the Manage row is the admin's only
assert b'class="tile reg"' in html and b"id=setupT" not in html and b"id=setup " not in html  # registered: the green tile
# B6: the Registered tile pushes This iPhone over Apps (no jump to Settings); Help's tile pushes /help over the tab showing
assert b'<a class="tile reg" href=/this-iphone data-push>' in html and b"go('settings')" not in html and b'go("settings")' not in html
assert b"function helpOpen(id,from){" in html and b"function tabTop(t){" in html and b"let under=tabTop();" in html
r = c.get("/this-iphone", base_url="https://localhost"); tp = r.data.decode()
assert r.status_code == 200 and "<h1>This iPhone</h1>" in tp and '<a class="bar back" href="/#apps"' in tp and ">SideDrop</a>" in tp
assert "<div>Status</div><span class=val>Registered</span>" in tp and "<div>Model</div><span class=val>" in tp and "id=rDev" in tp
assert A.app.test_client().get("/this-iphone").status_code == 302  # signed out: the sign-in page
assert b"#changes" not in html and b"'changes'" not in html and b"t-changes" not in html and b"/sign" not in html and b"Sign IPA" not in html
c.get("/logout", base_url="https://localhost"); c.post("/login", data={"password": "hunter2-but-longer"}, base_url="https://localhost")
assert b"Every app on the Apps tab can install on this iPhone." in c.get("/", base_url="https://localhost").data
assert A.profile_udids() == {"00008130-AAAA"} and (tmp / "signed" / "Demo.ipa").exists()
# F15 version lines: the registered iPhone's PRODUCT and the commit at the bottom of Apps and Settings (F26: About is gone); unregistered: plain iPhone
os.environ["SIDEDROP_COMMIT"] = "9dc9923"; assert A.read_commit() == "9dc9923"; del os.environ["SIDEDROP_COMMIT"]
A.COMMIT = "9dc9923"
html = c.get("/", base_url="https://localhost").data.decode()
assert html.count('<p class=ver data-m="iPhone16,1">iPhone16,1, SideDrop</p><p class="ver vc">9dc9923</p>') == 2, html.count("class=ver")
apps_tab = html[html.index("id=t-apps"):]; apps_tab = apps_tab[:apps_tab.index("</section>")]
settings_tab = html[html.index("id=t-settings"):]; settings_tab = settings_tab[:settings_tab.index("</section>")]
assert "9dc9923" in apps_tab and "9dc9923" in settings_tab
assert settings_tab.index(">Sign Out</a>") < settings_tab.index("class=ver")  # Sign Out, then the version line
assert "navigator.language" in html and "like Mac OS X" in html
html = A.app.test_client().get("/?enrolled=" + A.device_token("00008130-AAAA")).data.decode()  # signed out: the sign-in page has it
assert 'data-m="iPhone16,1"' in html and "9dc9923" in html
anon = A.app.test_client(); anon.post("/login", data={"password": "hunter2-but-longer"})
html = anon.get("/").data.decode()
assert html.count('<p class=ver data-m="iPhone">iPhone, SideDrop</p>') == 2 and "iPhone16,1" not in html
(tmp / "products.json").unlink()  # registered before F15: the PRODUCT in Apple's device name, else its model
A.save_json(A.DEVICES, {"at": 1, "data": [{"attributes": {"udid": "00008130-AAAA", "name": "Sam iPhone15,2", "model": "iPhone 14 Pro"}}]})
assert A.device_model("00008130-AAAA") == "iPhone15,2"
A.save_json(A.DEVICES, {"at": 1, "data": [{"attributes": {"udid": "00008130-AAAA", "name": "Sam", "model": "iPhone 14 Pro"}}]})
assert A.device_model("00008130-AAAA") == "iPhone 14 Pro" and A.device_model("other") == "iPhone" and A.device_model(None) == "iPhone"
(tmp / "devices.json").unlink(); A.save_product("00008130-AAAA", "iPhone16,1")
# B41: a new iPhone restored from the old one's backup carries the old one's device cookie. The page keeps the screen it saw
# (screen cookie, CSS width x height x devicePixelRatio); a screen no iPhone16,1 has drops the cookie and shows Register
b41 = A.app.test_client(); b41.post("/login", data={"password": "hunter2-but-longer"})
b41.set_cookie("device", A.device_token("00008130-AAAA")); b41.set_cookie("screen", "393x852x3")  # iPhone16,1's own screen
h = b41.get("/").data.decode(); assert 'class="tile reg"' in h and "id=setupT" not in h and 'href="itms-services' in h
b41.set_cookie("screen", "375x812x3"); assert 'class="tile reg"' in b41.get("/").data.decode()  # Display Zoom: same phone
b41.set_cookie("screen", "375x667x2")  # an iPhone SE's screen: another phone
r = b41.get("/"); h2 = r.data.decode()
assert "id=setupT" in h2 and 'class="tile reg"' not in h2 and 'href="itms-services' not in h2 and "Waiting for Apple" not in h2
assert b41.get_cookie("device") is None, "the other phone's cookie is dropped"
assert 'document.cookie="screen="' in h  # the page sends its screen
# a stale screen cookie never locks a new registration out: that page sends the screen too, and reloads once with it
assert 'document.cookie="screen="' in h2 and 'includes("screen="+s))location.reload()' in h2
assert 'location.reload()' not in anon.get("/").data.decode().split('document.cookie="screen="')[1][:120]  # unregistered: no reload
# B41: the always-there 'Register this as a new iPhone' button, on Apps near the install rows and in Settings: it drops the cookie
nw = A.app.test_client(); nw.post("/login", data={"password": "hunter2-but-longer"}); nw.set_cookie("device", A.device_token("00008130-AAAA"))
h = nw.get("/").data.decode(); assert 'class="tile reg"' in h
assert h.count('<form method=post action=/new-iphone') == 2 and h.count(">Register this as a new iPhone</button>") == 2
assert h.index("action=/new-iphone") > h.index("id=t-apps") and h.index("action=/new-iphone", h.index("id=t-settings")) > 0
assert A.app.test_client().post("/new-iphone").status_code == 302  # signed out: no harm, the sign-in page
r = nw.post("/new-iphone"); assert r.status_code == 303 and r.location == A.SETUP_LINK and nw.get_cookie("device") is None
h = nw.get(r.location).data.decode(); assert "id=setupT" in h and "<div id=setup>" in h and 'class="tile reg"' not in h
A.COMMIT = ""
assert 'class="ver vc"' not in c.get("/", base_url="https://localhost").data.decode()  # no commit, no second line
# signed with the concrete app ID, never the profile's wildcard
assert signed_ents[-1]["application-identifier"] == "TEAM.com.me.demo"
assert signed_ents[-1]["keychain-access-groups"] == ["TEAM.com.me.demo"] and signed_ents[-1]["get-task-allow"] is False

# tampered / expired signatures are refused
assert A.app.test_client().post(path_qs(url).replace("Sam", "Eve"), data=body).status_code == 403
assert A.app.test_client().get("/af/Demo/game.iso?e=1&s=x").status_code == 403

# install page -> manifest -> ipa, all cookie-less
html = c.get("/").data.decode()
assert "Version 1.2<" in html  # marketing version, not the build number
m = unquote(re.search(r"download-manifest&url=([^\"]+)", html).group(1))
anon = A.app.test_client()
mf = plistlib.loads(anon.get(path_qs(m)).data)["items"][0]
assert mf["metadata"] == {"bundle-identifier": "com.me.demo", "bundle-version": "7", "kind": "software", "title": "Demo"}
assert anon.get(path_qs(mf["assets"][0]["url"])).status_code == 200

# first install tap: a one-time splash (Developer Mode, Help's screenshots; F26: no Stolen Device Protection) holds the tap, then carries it on; remembered per phone
fr = html.split("id=firstRun")
assert len(fr) == 2 and "hidden data-due=1" in fr[1][:40] and "/static/sdp1.jpg" not in fr[1] and "Stolen Device" not in fr[1] and "/static/dev3.jpg" in fr[1] and "firstRunGo(1)" in fr[1]
# F23: Developer Mode stays for every profile kind (iOS 27 asks for it for Ad Hoc too) and each place says why, the same words
why = "iOS 27 asks for Developer Mode once for apps installed outside the App Store. Turn it on, restart, then the app opens."
assert A.DEV_WHY == why and f"<p class=lead>{why}</p>" in fr[1] and "One setting, once per iPhone" not in html
assert f"<h3 id=devT>Developer Mode Required</h3><p>{why}</p>" in html and "It needs Developer Mode, like every app here" not in html
assert "e.target.closest('a[href^=\"itms-services:\"],#ifzb')" in html and html.count("/static/dev1.jpg") == 1  # catches every install link; Developer Mode's steps also in Help (its own page)
assert A.app.test_client().post("/first-run").status_code == 403
assert c.post("/first-run").status_code == 204 and list(A.load_json(A.FIRST_RUN)) == ["00008130-AAAA"]
html = c.get("/").data.decode()
assert "id=firstRun" not in html and html.count("/static/dev1.jpg") == 0 and 'href="itms-services' in html  # second tap: straight to iOS (F26: Help's copy is on /help)

# install tracking for the install page: the manifest and app carry the page's token (outside the signature), the page polls it
tk = "ab" * 12
assert anon.get(path_qs(m) + "&t=" + tk).status_code == 200 and c.get(f"/install/{tk}").json == {"manifest": True, "started": False}
mf = plistlib.loads(anon.get(path_qs(m) + "&t=" + tk).data)["items"][0]
assert mf["assets"][0]["url"].endswith("&t=" + tk) and anon.get(path_qs(mf["assets"][0]["url"])).status_code == 200
assert c.get(f"/install/{tk}").json == {"manifest": True, "started": True} and anon.get(f"/install/{tk}").status_code == 403
assert anon.get(path_qs(m) + "&t=../x").status_code == 200 and "../x" not in A.INSTALLS

# AltStore source mirroring: downloads new versions, skips unchanged ones
class Resp:
    def __init__(s, body): s.body = body
    def json(s): return s.body
    def raise_for_status(s): pass
    def iter_content(s, n): yield s.body
    def __enter__(s): return s
    def __exit__(s, *a): pass
gets = []
def fake_get(url, **kw):
    gets.append(url)
    if url.endswith(".json"):
        return Resp({"apps": [{"bundleIdentifier": "io.x.tennis", "name": "TennisMod", "versions": [{"version": "1.5", "downloadURL": "https://gh/t.ipa"}]},
                              {"bundleIdentifier": "io.x.tennis", "versions": [{"version": "1.4", "downloadURL": "https://gh/old.ipa"}]}]})
    return Resp((tmp / "apps" / "Demo.ipa").read_bytes())
A.requests.get, A.SOURCES = fake_get, [("https://src/source.json", [], False)]
A.sync_sources(); A.sync_sources()
assert (tmp / "apps" / "io.x.tennis.ipa").read_bytes() == (tmp / "apps" / "Demo.ipa").read_bytes()
assert gets.count("https://gh/t.ipa") == 1 and "https://gh/old.ipa" not in gets  # first of a bundle ID only
# a third-party source takes only the listed bundle IDs and lists them on their own
A.SOURCES = [("https://other/source.json", ["io.x.tennis", "nope"], True)]
A.sync_sources()
assert (tmp / "apps" / ".io.x.tennis.third").exists()
html = c.get("/").get_data(as_text=True)
assert "Third-party apps" in html and "Install TennisMod" in html
A.SOURCES = [("https://other/source.json", ["nope"], True)]; (tmp / "apps" / ".io.x.tennis.version").unlink(); A.sync_sources()
assert not (tmp / "apps" / ".io.x.tennis.version").exists()
A.SOURCES = [("https://src/source.json", [], False)]; A.sync_sources()
assert not (tmp / "apps" / ".io.x.tennis.third").exists()
# the page's background check syncs the source, throttled to once a minute; page loads themselves don't wait on it
n = gets.count("https://src/source.json"); A.last_sync[0] = 0
c.get("/")
assert gets.count("https://src/source.json") == n
assert A.app.test_client().post("/check").status_code == 403
assert "stamp" in c.post("/check").json; c.post("/check")
assert c.post("/check").json["build"] == A.BUILD and f"<meta name=build content={A.BUILD}>" in c.get("/").data.decode()  # an open page reloads on a new deploy
assert gets.count("https://src/source.json") == n + 1

# CI trigger needs the token
A.SYNC_TOKEN = "tok"
assert anon.post("/sync").status_code == 403
assert anon.post("/sync", headers={"Authorization": "Bearer nope"}).status_code == 403
# ...the right one gets 202, and its background run syncs then re-signs (run in line here, so a missing function fails the
# test). T4: never as a real thread: one left running re-signed Demo.ipa under load inside a later subprocess.run stub (the
# explicit App ID check's seen_in) and broke it
real_sync, real_rl, sync_steps = A.sync_if_stale, A.resign_logged, []
A.sync_if_stale, A.resign_logged = lambda age: sync_steps.append(("sync", age)), lambda: sync_steps.append("resign")
threading.Thread.start = lambda self: self.run()
try:
    assert anon.post("/sync", headers={"Authorization": "Bearer tok"}).status_code == 202
finally:
    threading.Thread.start, A.sync_if_stale, A.resign_logged = start, real_sync, real_rl
assert sync_steps == [("sync", 0), "resign"], sync_steps

# apps outside the wildcard get re-IDed under it; ones inside are left alone
assert A.fit_bundle_id("com.me.demo") is None
assert A.fit_bundle_id("com.mariopartyrd.partyboard") == "com.me.partyboard"
with zipfile.ZipFile(tmp / "pb.ipa", "w") as z:
    z.writestr("Payload/PB.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": "com.mario.pb"}, fmt=plistlib.FMT_BINARY))
    z.writestr("Payload/PB.app/PlugIns/W.appex/Info.plist", plistlib.dumps({"CFBundleIdentifier": "com.mario.pb.widget"}))
    z.writestr("Payload/PB.app/Base.lproj/Info.plist", b"not a plist")
    z.writestr("Payload/PB.app/PB", b"\xca\xfe")
A.retarget(tmp / "pb.ipa", tmp / "pb2.ipa", "com.mario.pb", "com.me.pb")
with zipfile.ZipFile(tmp / "pb2.ipa") as z:
    assert plistlib.loads(z.read("Payload/PB.app/Info.plist"))["CFBundleIdentifier"] == "com.me.pb"
    assert plistlib.loads(z.read("Payload/PB.app/PlugIns/W.appex/Info.plist"))["CFBundleIdentifier"] == "com.me.pb.widget"
    assert z.read("Payload/PB.app/PB") == b"\xca\xfe"
# iFizBox gets our certificate inside it, so friends never pick one; other apps don't
A.P12.write_bytes(b"p12bytes")
with zipfile.ZipFile(tmp / "ifz.ipa", "w") as z:
    z.writestr("Payload/iFizBox.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": "com.ryha.ifizbox"}))
    z.writestr("Payload/iFizBox.app/ifizbox-identity.plist", b"stale")
seen_in = []
A.subprocess.run, run0 = lambda cmd, **kw: seen_in.append(zipfile.ZipFile(cmd[-1]).read("Payload/iFizBox.app/ifizbox-identity.plist")), A.subprocess.run
A.sign_ipa(tmp / "ifz.ipa", tmp / "ifz-signed.ipa")
A.subprocess.run = lambda cmd, **kw: seen_in.append(zipfile.ZipFile(cmd[-1]).namelist())
A.sign_ipa(tmp / "apps" / "Demo.ipa", tmp / "demo-signed.ipa")
A.subprocess.run = run0
ident = plistlib.loads(seen_in[0])
assert ident == {"p12": b"p12bytes", "password": A.P12_PASSWORD, "profile": A.PROFILE.read_bytes()}, ident
# and sidedrop's sources as web/transfer.link, iFizBox's import link (gzipped JSON, base64url)
import base64, gzip, json
with zipfile.ZipFile(tmp / "ifz-src.ipa", "w") as z:
    z.writestr("Payload/iFizBox.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": "com.ryha.ifizbox"}))
A.subprocess.run = lambda cmd, **kw: seen_in.append(zipfile.ZipFile(cmd[-1]).read("Payload/iFizBox.app/web/transfer.link").decode())
A.sign_ipa(tmp / "ifz-src.ipa", tmp / "ifz-src-signed.ipa"); A.subprocess.run = run0
d = seen_in[-1].removeprefix("ifizbox://import?d=")
sent = json.loads(gzip.decompress(base64.urlsafe_b64decode(d + "=" * (-len(d) % 4))))
assert sent["v"] == 1 and sent["sources"][:2] == ["https://provenance-emu.com/apps.json", "https://fizl0.github.io/apps/source.json"], sent
assert not any("ifizbox-identity" in n for n in seen_in[1]) and not (tmp / ".ifz-signed.ipa.in").exists()
# an explicit App ID with Push (the paid-signing-service way): every app keeps its own bundle ID, iFizBox's too, extensions keep
# theirs; the entitlements carry the profile's App ID, the keychain group narrowed to it
prof0, bid0 = A.PROFILE.read_bytes(), A.BUNDLE_ID
A.BUNDLE_ID = "com.me.sideload"
A.PROFILE.write_bytes(plistlib.dumps({"Entitlements": {"application-identifier": "TEAM.com.me.sideload", "aps-environment": "production",
    "com.apple.developer.team-identifier": "TEAM", "keychain-access-groups": ["TEAM.*", "com.apple.token"], "get-task-allow": False,
    "com.apple.security.application-groups": []}}))
def look(cmd, **kw):
    with zipfile.ZipFile(cmd[-1]) as z:
        seen_in.append(({n: plistlib.loads(z.read(n))["CFBundleIdentifier"] for n in z.namelist() if n.endswith("/Info.plist") and ".lproj/" not in n},
                        plistlib.loads(Path(cmd[cmd.index("-e") + 1]).read_bytes()), "--rm_watch" in cmd))
A.subprocess.run = look
for ipa in ("pb.ipa", "ifz-src.ipa"):
    A.sign_ipa(tmp / ipa, tmp / "explicit-signed.ipa")
A.subprocess.run = run0
(pb_ids, pb_ents, pb_rm), (ifz_ids, ifz_ents, _) = seen_in[-2:]
assert pb_ids == {"Payload/PB.app/Info.plist": "com.mario.pb", "Payload/PB.app/PlugIns/W.appex/Info.plist": "com.mario.pb.widget"} and pb_rm
assert ifz_ids == {"Payload/iFizBox.app/Info.plist": "com.ryha.ifizbox"}
# B23: each app's own keychain group first (TEAM.<its bundle ID>, its default), then the App ID's: one app clearing its items
# no longer signs the others out
assert pb_ents == {"application-identifier": "TEAM.com.me.sideload", "aps-environment": "production", "com.apple.developer.team-identifier": "TEAM",
    "keychain-access-groups": ["TEAM.com.mario.pb", "TEAM.com.me.sideload"], "get-task-allow": False, "com.apple.security.application-groups": []}, pb_ents
assert ifz_ents == {**pb_ents, "keychain-access-groups": ["TEAM.com.ryha.ifizbox", "TEAM.com.me.sideload"]}, ifz_ents
A.PROFILE.write_bytes(prof0); A.BUNDLE_ID = bid0
# B23: signed apps keep their own app-group folders and keychain (iFizBox B211/B227's group fix, SideDrop's own copy).
# The original executable's entitlements: from a real zsign-signed arm64 executable (fixtures/groupfix-probe.ipa, an empty
# main ad hoc signed with two groups and a keychain group), from built Mach-Os (thin, fat with a 32-bit slice first), and None
# for an unsigned or damaged one
probe = Path(__file__).with_name("fixtures") / "groupfix-probe.ipa"
probe_ents = {"application-identifier": "ORIGTEAM.com.example.probe", "keychain-access-groups": ["ORIGTEAM.com.example.probe"],
              "com.apple.security.application-groups": ["group.com.example.probe", "group.com.example.shared"]}
assert A.ipa_entitlements(probe) == probe_ents, A.ipa_entitlements(probe)
import io, struct
def macho(ents, signed=True):
    xml = plistlib.dumps(ents)
    blob = struct.pack(">II", 0xFADE7171, 8 + len(xml)) + xml
    sig = struct.pack(">III", 0xFADE0CC0, 20 + len(blob), 1) + struct.pack(">II", 5, 20) + blob
    cmd = struct.pack("<IIII", 0x1D, 16, 64, len(sig)) if signed else struct.pack("<II", 0x19, 8) + b"\0" * 8
    return (struct.pack("<IiiIIIII", 0xFEEDFACF, 0x0100000C, 0, 2, 1, 16, 0, 0) + cmd).ljust(64, b"\0") + sig
thin = macho({"keychain-access-groups": ["X.a"]})
assert A.macho_entitlements(io.BytesIO(thin)) == {"keychain-access-groups": ["X.a"]}
fat = struct.pack(">II", 0xCAFEBABE, 2) + struct.pack(">IIIII", 12, 9, 64, 32, 0) + struct.pack(">IIIII", 0x0100000C, 0, 128, len(thin), 0)
fat = fat.ljust(64, b"\0") + struct.pack("<I", 0xFEEDFACE).ljust(64, b"\0") + thin
assert A.macho_entitlements(io.BytesIO(fat)) == {"keychain-access-groups": ["X.a"]}
assert A.macho_entitlements(io.BytesIO(macho({}, signed=False))) is None and A.macho_entitlements(io.BytesIO(thin[:70])) is None
assert A.macho_entitlements(io.BytesIO(b"not a mach-o")) is None and A.ipa_entitlements(tmp / "apps" / "Demo.ipa") is None  # no executable
# the plan: the original's groups the profile lacks, always to the app's own folder (target ""), keychain when it named any
assert A.group_fix_plan(None, {}) is None and A.group_fix_plan({"com.apple.security.application-groups": []}, {}) is None
assert A.group_fix_plan(probe_ents, {"com.apple.security.application-groups": ["group.com.example.shared"]}) == {
    "groups": ["group.com.example.probe"], "target": "", "keychain": True}
assert A.group_fix_plan({"keychain-access-groups": ["T.x"]}, {}) == {"groups": [], "target": "", "keychain": True}
# C65 (iFizBox B327): isolate, the app's own keychain group, whenever the signed app has two (its own and TEAM.<App ID>):
# every app gets the fix then, even one whose original names nothing; one group (the App ID's own app) needs none
assert A.group_fix_plan(None, {}, ["T.com.a", "T.com.me.sideload"]) == {"groups": [], "target": "", "keychain": False, "isolate": "T.com.a"}
assert A.group_fix_plan({"keychain-access-groups": ["O.x"]}, {}, ["T.com.a", "T.com.me.sideload"]) == {
    "groups": [], "target": "", "keychain": True, "isolate": "T.com.a"}
assert A.group_fix_plan(None, {}, ["T.com.me.sideload"]) is None and A.group_fix_plan(None, {}, []) is None
assert A.group_fix_plan({"keychain-access-groups": ["O.x"]}, {}, ["T.com.me.sideload"]) == {"groups": [], "target": "", "keychain": True}
# sign_ipa: the config beside where zsign -l puts the dylib (the .app's top level, @executable_path), the dylib injected with
# -l, the profile's own app groups kept in the entitlements; an app that needs none (Demo) and iFizBox's own IPA get neither
A.BUNDLE_ID = "com.me.sideload"
A.PROFILE.write_bytes(plistlib.dumps({"Entitlements": {"application-identifier": "TEAM.com.me.sideload", "com.apple.developer.team-identifier": "TEAM",
    "keychain-access-groups": ["TEAM.*"], "get-task-allow": False, "com.apple.security.application-groups": ["group.com.me.sideload"]}}))
gf = []
gf_bytes = A.GROUPFIX_DYLIB.read_bytes()
def look_gf(cmd, **kw):
    if "-l" in cmd:  # B24: zsign signs the -l dylib in place, so it gets a writable copy, never the committed file
        l = Path(cmd[cmd.index("-l") + 1])
        assert l != A.GROUPFIX_DYLIB and l.read_bytes() == A.GROUPFIX_DYLIB.read_bytes() and os.access(l, os.W_OK), l
        with open(l, "r+b") as f:  # what zsign does to it
            f.seek(0, 2); f.write(b"\0" * 4096)
    with zipfile.ZipFile(cmd[-1]) as z:
        conf_ = [plistlib.loads(z.read(n)) for n in z.namelist() if n.endswith("/sidedrop-groupfix.plist")]
        gf.append((cmd[cmd.index("-l") + 1] if "-l" in cmd else None, conf_, [n for n in z.namelist() if "groupfix" in n],
                   plistlib.loads(Path(cmd[cmd.index("-e") + 1]).read_bytes())))
A.subprocess.run = look_gf
for ipa in (probe, tmp / "apps" / "Demo.ipa"):
    A.sign_ipa(ipa, tmp / "gf-signed.ipa")
ifz_gf = tmp / "ifz-gf.ipa"
with zipfile.ZipFile(ifz_gf, "w") as z:
    z.writestr("Payload/iFizBox.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": "com.ryha.ifizbox", "CFBundleExecutable": "iFizBox"}))
    z.writestr("Payload/iFizBox.app/iFizBox", macho(probe_ents))
A.sign_ipa(ifz_gf, tmp / "gf-signed.ipa")
A.subprocess.run = run0
# B25: a failing zsign's error names the app, the exit code and zsign's last line, never its command line (which holds the P12
# password), on the Apps page, in the log and in the traceback; a password zsign echoes is blanked too
import contextlib, io, subprocess as SP25, traceback
pw0, A.P12_PASSWORD = A.P12_PASSWORD, "p12-secret-b25-xyzzy"
def zsign_fails(how):
    def run(cmd, **kw):
        assert A.P12_PASSWORD in map(str, cmd)  # what subprocess's own error would have printed
        if how == "exit":
            raise SP25.CalledProcessError(2, cmd, output="", stderr=f">>> Signing with {A.P12_PASSWORD}\n>>> Can't Load P12 or PEM File!\n\n")
        if how == "echo":
            raise SP25.CalledProcessError(1, cmd, output="", stderr=f">>> Bad password: {A.P12_PASSWORD}\n")
        if how == "timeout":
            raise SP25.TimeoutExpired(cmd, 600, stderr=b">>> Signing...\n")
        raise FileNotFoundError(2, "No such file or directory", "zsign")
    return run
for how, says in (("exit", "Couldn't sign Demo: zsign exited with 2: >>> Can't Load P12 or PEM File!"),
                  ("timeout", "Couldn't sign Demo: zsign took over 600s: >>> Signing..."),
                  ("echo", "Couldn't sign Demo: zsign exited with 1: >>> Bad password: …")):
    A.subprocess.run = zsign_fails(how)
    log25 = io.StringIO()
    try:
        with contextlib.redirect_stdout(log25):
            A.sign_ipa(tmp / "apps" / "Demo.ipa", tmp / "b25-signed.ipa")
        raise AssertionError("no error")
    except A.SignFailed as e:
        tb = "".join(traceback.format_exception(e))
        assert e.__context__ is None and e.__cause__ is None, "no link to subprocess's error and its argv"
        assert A.P12_PASSWORD not in tb + log25.getvalue() and str(e) == says, (str(e), tb, log25.getvalue())
        assert log25.getvalue().strip(), "zsign's output still reaches the log"
A.subprocess.run = zsign_fails("missing")
try:
    A.sign_ipa(tmp / "apps" / "Demo.ipa", tmp / "b25-signed.ipa"); raise AssertionError("no error")
except A.SignFailed as e:
    assert str(e) == "Couldn't sign Demo: zsign didn't start (No such file or directory)", str(e)
A.subprocess.run = zsign_fails("exit")
os.utime(tmp / "apps" / "Demo.ipa")  # Demo's signed copy is stale, so the page and resign_logged sign it
log25 = io.StringIO()
with contextlib.redirect_stdout(log25):
    page25 = c.get("/").data.decode()
    A.resign_logged()
    rp25, A.regen_profile = A.regen_profile, lambda: None  # keep the profile the tests above wrote
    A.resign_all()
    A.regen_profile = rp25
    A.resign_bg_loop()  # resign_bg["again"] is False: one pass, then it returns
assert "Couldn&#39;t sign Demo: zsign exited with 2" in page25 and A.P12_PASSWORD not in page25, page25[:500]
for said25 in ("resign failed: ", "re-signing after new signing files failed: ", "re-signing after a registration failed: "):
    assert said25 + "Couldn't sign Demo: zsign exited with 2" in log25.getvalue(), (said25, log25.getvalue())
assert A.P12_PASSWORD not in log25.getvalue(), log25.getvalue()
A.subprocess.run, A.P12_PASSWORD = run0, pw0
with contextlib.redirect_stdout(io.StringIO()):
    A.resign_logged()  # Demo signed again for what follows
(p_l, p_conf, p_names, p_ents), (d_l, d_conf, d_names, _), (i_l, i_conf, i_names, _) = gf
assert Path(p_l).name == A.GROUPFIX_DYLIB.name == "sidedrop-groupfix.dylib", p_l  # the name it is loaded by
assert A.GROUPFIX_DYLIB.read_bytes() == gf_bytes, "a sign never changes the committed dylib"
assert not Path(p_l).exists() and not Path(p_l).parent.exists(), "the dylib's copy is removed after"
assert p_names == ["Payload/Probe.app/sidedrop-groupfix.plist"] and p_conf == [{
    "groups": ["group.com.example.probe", "group.com.example.shared"], "target": "", "keychain": True,
    "isolate": "TEAM.com.example.probe"}], (p_names, p_conf)
assert p_ents["com.apple.security.application-groups"] == ["group.com.me.sideload"], "the profile's own app groups stay"
assert p_ents["keychain-access-groups"] == ["TEAM.com.example.probe", "TEAM.com.me.sideload"], p_ents
# C65: Demo's original names nothing (no executable here), but it has a keychain group of its own: isolate only
assert Path(d_l).name == "sidedrop-groupfix.dylib" and d_names == ["Payload/Demo.app/sidedrop-groupfix.plist"] and d_conf == [{
    "groups": [], "target": "", "keychain": False, "isolate": "TEAM.com.me.demo"}], (d_l, d_names, d_conf)
assert i_l is None and i_names == [], gf  # never iFizBox's own IPA
assert not list(tmp.glob(".gf-signed.ipa*")), "the rewritten IPA and entitlements are cleaned up"
A.PROFILE.write_bytes(prof0); A.BUNDLE_ID = bid0
# the committed dylib: an arm64 dylib built from the current groupfix.m (build.sh writes its .source-sha256), loaded from
# @executable_path where zsign -l puts it, reading the config this signer writes; and the image ships it
import hashlib
gfm = Path(__file__).with_name("native") / "groupfix" / "groupfix.m"
dylib = A.GROUPFIX_DYLIB.read_bytes()
assert dylib[:8] == struct.pack("<Ii", 0xFEEDFACF, 0x0100000C) and struct.unpack("<I", dylib[12:16])[0] == 6, "an arm64 MH_DYLIB"
assert hashlib.sha256(gfm.read_bytes()).hexdigest() == Path(str(A.GROUPFIX_DYLIB) + ".source-sha256").read_text().strip(), \
    "groupfix.m changed: run native/groupfix/build.sh and commit the dylib"
assert b"@executable_path/sidedrop-groupfix.dylib" in dylib and A.GROUPFIX_CONFIG.encode() in dylib and f'@"{A.GROUPFIX_CONFIG}"' in gfm.read_text()
assert "COPY native/groupfix/sidedrop-groupfix.dylib ./native/groupfix/" in (Path(__file__).with_name("Dockerfile")).read_text()
# iFizBox gets its own category above Apps
(tmp / "signed" / "com.ryha.ifizbox.ipa").write_bytes((tmp / "ifz.ipa").read_bytes())
html = c.get("/").data.decode()
assert html.index("<h3 class=hdr>iFizBox</h3>") < html.index("<h3 class=hdr>Apps</h3>") < html.index("Demo")
# its GET opens the iFizBox tab (the install is that page's button); the tab has the install button with the manifest and the benefits
assert '<a class=tile href="https://ifizbox.com" target=_blank rel=noopener>' in html and 'id=t-ifizbox' in html and 'id=ifzb data-app="com.ryha.ifizbox" data-m="https://x.test/m/com.ryha.ifizbox.plist?e=' in html
assert "Your certificate, already in it" in html and "10 sources" in html
# F25: Home's iFizBox card: no "Why iFizBox" footer, the "Recommended" line, a green INSTALL that opens the page and starts the install once
card = html[html.index("<h3 class=hdr>iFizBox</h3>"):html.index("<h3 class=hdr>Apps</h3>")]
assert "Why" not in card and "class=ftr" not in card and '<small class=rec>Recommended: get update alerts and install more apps</small>' in card
assert '<a class="get go" id=ifzc data-app="com.ryha.ifizbox" data-title="com.ryha.ifizbox" aria-label="Install com.ryha.ifizbox" href=#ifizbox onclick="return ifzGo(this)">INSTALL</a>' in card
assert ".get.go{min-width:76px" in html and ".get:before{" in html and "background:var(--greenbtn)" in html, "the green is the INSTALL state's --greenbtn"
# B3: in dark themes every armed INSTALL keeps white text and the green border: .dark .get.go (0,3,0) outranks .dark .get, which sits after .get.go
assert ".dark .get.go{color:#fff;border-color:#2f7a17}" in html and ".dark .get.go.is-pressed{border-color:#255e12}" in html
assert html.index(".dark .get{") < html.index(".dark .get.go.is-pressed{"), "the pressed border comes after the ifzr rule and .dark .get"
# B5: plain blue buttons outside forms (Copy Link) take the blue pressed look at one class of weight; dark grey buttons hold with --barpress
# (iFizBox's --dk-btn-pressed), a rule that outranks .dark button.grey; a held mouse presses too, not through :active
assert ":where(button:not(.grey,.act,.gbtn,.get,.tile,.bar,.ok,.confin)).is-pressed{border-color:#1f3b67;background:linear-gradient(#5c7cb3," in html
assert ".dark button.grey.is-pressed{color:var(--text);border-color:var(--barpe);background:var(--barpress);" in html and ".dark button.grey{" in html
assert 'addEventListener("pointerdown",e=>{if(e.pointerType!=="mouse"||e.button)return;' in html and 'addEventListener("pointerup",e=>{if(e.pointerType==="mouse")unpress()})' in html
assert 'addEventListener("hashchange",()=>{if(ifzAuto&&cur=="ifizbox"){ifzAuto=0;ifzRun()}});' in html, "the page runs the install once, off the flag"
assert 'function ifzGo(c){if(ifzGot)return ifzOpen();ifzAuto=1;go("ifizbox");ifzAuto=0;return false}' in html, "the flag is set only for the card's tap"
# F50: once iOS is installing iFizBox (the install poll's stage 2), the card and the page's button say OPEN iFizBox and open ifizbox://;
# a refreshIn swap of t-apps/t-ifizbox marks them again; the state is only the page's variable (no storage, cookie or server)
assert "let ifzGot=0;" in html and 'function ifzOpen(){location.href="ifizbox://";return false}' in html
assert 'if(stage==2){ifzGot=1;ifzMark();' in html and 'if(ifzGot)return ifzOpen();' in html[html.index("function ifzRun()"):][:200]
assert 'c.textContent="OPEN";c.setAttribute("aria-label","Open "+c.dataset.title)' in html and 'b.textContent="Open "+b.dataset.title' in html
assert re.search(r'\["t-apps","t-ifizbox"\]\.forEach\([^;]+\);ifzMark\(\);', html), "refreshIn's swap keeps the label"
assert len(re.findall(r"ifzGot", html)) == 5 and not re.search(r"(localStorage|sessionStorage|cookie)[^;\n]{0,80}ifz(Got|Mark)|ifzGot[^;\n]{0,80}(localStorage|sessionStorage|cookie|fetch)", html)
# tabs: Apps, iFizBox, Settings (no Feather, no More, no Changes, and no Files tab while there are no files: F14)
assert re.findall(r"<a href=#(\w+)><svg", html) == ["apps", "ifizbox", "settings"] and "t-feather" not in html and "id=t-files" not in html and "t-changes" not in html
(tmp / "signed" / "com.ryha.ifizbox.ipa").unlink()
# per-app files sit under that app's Install button, not in Files
(tmp / "appfiles" / "Demo").mkdir(parents=True); (tmp / "appfiles" / "Demo" / "game.iso").write_bytes(b"iso")
html = c.get("/").data.decode()
a = re.search(r'href="(https://x\.test/af/Demo/game\.iso[^"]+)"', html).group(1).replace("&amp;", "&")
assert anon.get(path_qs(a)).data == b"iso"
r = anon.get(path_qs(a), headers={"Range": "bytes=1-2"})  # resumable
assert r.status_code == 206 and r.data == b"so"
# B38: an app's file is a download Safari prompts for (octet-stream, attachment), from a link that opens in Safari (xdl, a new page, no download attr)
r = anon.get(path_qs(a)); assert r.headers["Content-Type"] == "application/octet-stream" and r.headers["Content-Disposition"].startswith("attachment") and "game.iso" in r.headers["Content-Disposition"]
assert re.search(r'<a class="get blue xdl" href="https://x\.test/af/Demo/game\.iso[^"]*" target=_blank onclick=[^>]*>DOWNLOAD</a>', html)
assert anon.get(path_qs(a.replace("game.iso", "..%2F..%2Fadhoc.mobileprovision"))).status_code in (403, 404)
assert html.count("game.iso<") == 1
assert "steps(this)" in html and "Download game.iso" in html  # files turn INSTALL grey and become steps
(tmp / "appfiles" / "Demo" / "labels.txt").write_text("game.iso = the game disc\n")
html = c.get("/").data.decode()
assert "Download the game disc" in html and "labels.txt" not in html

# Manage opens as a page pushed in place; pressed looks come from JS (.is-pressed), never :active, which iOS leaves stuck
html = c.get("/").data.decode()
assert 'closest("a[data-push]")' in html and ":active{" not in html and ":active," not in html
# the inline scripts parse (a syntax error kills every button on the page)
import shutil, subprocess
if shutil.which("node"):
    for js in re.findall(r"<script>(.*?)</script>", html, re.S):
        (tmp / "inline.js").write_text(js)
        r = subprocess.Popen(["node", "--check", str(tmp / "inline.js")], stderr=subprocess.PIPE, text=True)  # subprocess.run is stubbed above
        assert r.wait() == 0, r.stderr.read()

# F18 themes: the nine palettes in iFizBox's order, each a CSS block on the page with every token its tone's default sets, and (F20) a row
# in its tone's Settings > Theme checklist
assert A.THEMES == {"light": ["classic", "sepia", "solarized"], "dark": ["oled", "gunmetal", "midnight", "linen", "nord", "dracula"]}
assert A.THEME_DEFAULT == {"light": "classic", "dark": "gunmetal"}  # F35: Gunmetal is the dark default, as iFizBox
toks = lambda css: set(re.findall(r"--([a-z]+):", css))
theme_lists = {t: c.get(f"/theme/{t}", base_url="https://localhost").data.decode() for t in ("light", "dark")}
for n, (tone, label, color, css) in A.PALETTES.items():
    assert f"html[data-theme={tone}][data-palette={n}]{{" in html and f"data-v={n} " in theme_lists[tone] and f"<div>{label}</div>" in theme_lists[tone], n
    assert f"data-v={n} " not in theme_lists["dark" if tone == "light" else "light"], n
    assert toks(A.PALETTES[A.THEMES[tone][0]][3]) <= toks(css), (n, toks(A.PALETTES[A.THEMES[tone][0]][3]) - toks(css))
    assert f"html[data-palette={n}]{{--seg:" in html and n in A.SWATCH, n  # F20: its segmented control's colours and its swatch
# B4: themeMarks is defined only by Settings > Theme's script, so the main page calls it only behind a guard
assert "function themeMarks(" not in html and html.count("themeMarks()") == html.count("if(window.themeMarks)themeMarks()"), "an unguarded themeMarks() on the main page"
assert "darkSw" not in html and "data-tk=" not in html and "Display" not in html  # F20: the theme lists left the Settings tab for Settings > Theme

# F20 Settings > Theme, as iFizBox's: a Theme row (its tile) in Settings pushes it; Mode is a segmented control, Themes' Light and Dark rows
# push their checklists (the tone's default ticked until themeMarks reads the stored choice) with a preview under them
settings_tab = html[html.index("id=t-settings"):]; settings_tab = settings_tab[:settings_tab.index("</section>")]
ico = lambda name: str(A.row_icon(name))  # str: Markup + str would escape the str
assert '<a class="row mrow" href=/theme data-push>' + ico("theme") + "<div>Theme</div><span class=val id=themeV>Classic</span></a>" in settings_tab
assert "Update Alerts" not in settings_tab and "id=pushSw" not in settings_tab  # C2: no update alerts
# F26, the user's concept: the groups in order (This iPhone; Theme; Add to Home Screen; Help), each footer under its group,
# then Sign Out and the version line; no iFizBox row (the tab bar has it), no About, no 'iPhones used' (Manage > iPhones has it)
assert re.findall(r'<div class="g[^"]*" id=(s\w+)>', settings_tab) == ["sThis", "sTV", "sTheme", "sHome", "sHelp", "sAdmin"]  # F40: Apple TV
assert '<a class="row mrow" href=/apple-tv data-push>' + ico("appleTV") + "<div>Apple TV</div></a>" in settings_tab and "#appletv" not in html  # F48: a friend's row is unchanged
# B19: a signed-in non-admin's way in to Admin Settings: an Admin Login row (after Help) that pushes /admin's password prompt
assert '<a class="row mrow" href=/admin data-push id=adminRow>' + ico("lock") + "<div>Admin Login</div></a>" in settings_tab
assert settings_tab.index("id=sHelp") < settings_tab.index("id=sAdmin") < settings_tab.index("Sign Out")
assert ico("status") + "<div>Status</div><span class=val>Registered</span>" in settings_tab
for gone in (">iFizBox<", "#ifizbox", "About", "iPhones used", ico("slots"), "Stolen Device", "<details", "class=tile", "class=pair", "g split"):
    assert gone not in settings_tab, gone
# F29: no 'This iPhone' title; a user has no Admin Settings or Share row; Theme sits under Preferences; Settings doesn't rubber-band
assert "This iPhone</h3>" not in settings_tab and "Admin Settings" not in settings_tab and "id=shareRow" not in settings_tab and "<div>Share</div>" not in settings_tab
assert re.findall(r"<h3 class=hdr>([^<]+)</h3>", settings_tab) == ["Preferences"] and settings_tab.index("Preferences</h3>") < settings_tab.index("<div>Theme</div>")
# B20: Settings scrolls: F29's overscroll-behavior-y:none on #scr (by :has while Settings showed) left it not scrolling on the iPhone, so
# Admin Login and Sign Out were out of reach. No rule for #scr or #t-settings may set overflow:hidden, a height or overscroll-behavior:none
# B22: and it rubber-bands even when it all fits: no min-height override, so it keeps .page's min-height:calc(100% + 1px)
assert "#t-settings{min-height" not in html and ".page{min-height:calc(100% + 1px)}" in html and "overscroll-behavior-y:none" not in html and ":has(>#t-settings" not in html
page_css = re.sub(r"/\*.*?\*/", "", "".join(re.findall(r"<style>(.*?)</style>", html, re.S)), flags=re.S)
scr_rules = [(s, b) for s, b in re.findall(r"([^{}]*)\{([^{}]*)\}", page_css) if re.search(r"#scr\b|#t-settings\b", s)]
assert any("overflow-y:auto" in b for s, b in scr_rules), scr_rules
for s, b in scr_rules:
    assert not re.search(r"overflow(-y)?:hidden|(?<![-\w])(max-)?height:|overscroll-behavior(-y)?:none|touch-action:none", b), (s, b)
order = [settings_tab.index(s) for s in ("<div>Status</div>", "Every app on the Apps tab can install on this iPhone.</p>",
                                         "<div>Theme</div>",
                                         '<a class="row mrow" href=/home-screen data-push>' + ico("homeScreen") + "<div>Add to Home Screen</div></a>",
                                         "Open SideDrop from your Home Screen like an app.</p>",
                                         '<a class="row mrow" href=/help data-push id=helpRow>' + ico("help") + "<div>Help</div></a>",
                                         '<a class="b grey out" href=/logout>Sign Out</a>', "class=ver")]
assert order == sorted(order), order
assert '"classic": "Classic"' in settings_tab and "function themeVal()" in settings_tab  # the Theme row's detail follows the theme showing
# Help (pushed, back Settings): Problems (Register iPhone Didn't Work with the SDP steps, An App Won't Install, Developer Mode as today), then
# Getting Started (Add to Home Screen, Notifications in Apps, More Apps with iFizBox); Stolen Device Protection is only under the first
r = c.get("/help", base_url="https://localhost"); hp = r.data.decode()
assert r.status_code == 200 and "<h1>Help</h1>" in hp and '<a class="bar back" href="/#settings"' in hp and ">Settings</a>" in hp
assert re.findall(r"<h3 class=hdr>([^<]+)</h3>", hp) == ["Problems", "Getting Started"]
assert re.findall(r"<details id=(\w+)><summary>.*?<span>([^<]+)</span>", hp) == [
    ("register", "Register iPhone Didn't Work"), ("install", "An App Won't Install"), ("dev", "Turn on Developer Mode"),
    ("a2hs", "Add to Home Screen"), ("notify", "Notifications in Apps"), ("more", "More Apps with iFizBox")], re.findall(r"<details id=(\w+)><summary>.*?<span>([^<]+)</span>", hp)
reg = hp[hp.index("<details id=register>"):hp.index("<details id=install>")]
assert "Tap <b>Register iPhone</b> again, then <b>Allow</b>" in reg and "<b>Profile Downloaded</b>" in reg and "<b>Install</b>" in reg
ins = hp[hp.index("<details id=install>"):hp.index("<details id=dev>")]  # F33: Install only shows once registered, so no registration step
assert "Registered" not in ins and "egister" not in ins and re.findall(r"<li>(.*?)</li>", ins) == [
    "An app stuck half-installed (a grey icon): delete it from the Home Screen, then tap GET again.", "Installed but it won't open? Turn on Developer Mode, below."]
assert "wait timer" in reg and "/static/sdp1.jpg" in reg and "at home" in reg and hp.count("/static/sdp1.jpg") == 1
assert f"<span>Turn on Developer Mode</span></summary><p>{A.DEV_WHY}</p>" in hp  # F23: Help says why too
assert "/static/dev3.jpg" in hp[hp.index("<details id=dev>"):] and "class=shot" in hp and ".shot{" in hp  # its own copy of the steps' look
assert c.get("/home-screen", base_url="https://localhost").status_code == 200 and "<h1>Add to Home Screen</h1>" in c.get("/home-screen", base_url="https://localhost").data.decode()
assert A.app.test_client().get("/help").status_code == 302 and A.app.test_client().get("/home-screen").status_code == 302  # signed out: the sign-in page
assert "function helpOpen(id,from)" in html and 'function devDone(show){devAsk.hidden=true;if(show)helpOpen("dev")' in html  # Show Me opens Help at Developer Mode
assert A.ROW_ICONS["theme"][0] == "#4650b4"  # rowicons.js ROW_ICONS.theme: indigo "contrast"
r = c.get("/theme", base_url="https://localhost"); tp = r.data.decode()
assert r.status_code == 200 and "<h1>Theme</h1>" in tp and '<a class="bar back" href="/#settings"' in tp and ">Settings</a>" in tp
seg = re.search(r'<div class="seg" role=radiogroup aria-label="Mode" data-tk=mode>(.*?)</div>', tp).group(1)
assert re.findall(r"data-v=(\w+) aria-checked=(\w+)[^>]*>(\w+)<", seg) == [("auto", "true", "Automatic"), ("light", "false", "Light"), ("dark", "false", "Dark")]
assert "onclick=\"themeSet('mode',this.dataset.v)\"" in seg and "<h3 class=hdr>Mode</h3>" in tp and "<h3 class=hdr>Themes</h3>" in tp
assert '<a class="row mrow" href=/theme/light data-push><div>Light</div><span class=val data-tv=lightTheme>Classic</span></a>' in tp
assert '<a class="row mrow" href=/theme/dark data-push><div>Dark</div><span class=val data-tv=darkTheme>Gunmetal</span></a>' in tp
assert "Automatic switches between your Light and Dark themes" in tp and 'themePreview("' not in tp
assert c.get("/display", base_url="https://localhost").data.decode() == tp  # Display's old address still opens Theme
for tone, first in (("light", "classic"), ("dark", "gunmetal")):
    tl = theme_lists[tone]
    assert f"<h1>{tone.title()}</h1>" in tl and '<a class="bar back" href="/theme"' in tl and f'themePreview("{tone}");' in tl
    ticks = re.findall(r'class="row ck" role=radio data-v=(\w+) aria-checked=(\w+)', tl)
    assert ticks == [(n, str(n == first).lower()) for n in A.THEMES[tone]], ticks
    assert f"data-tk={tone}Theme" in tl and A.THEME_FOOTERS[tone] in tl and "<div class=tpv aria-hidden=true inert>" in tl
assert c.get("/theme/blue", base_url="https://localhost").status_code == 404
assert A.app.test_client().get("/theme").status_code == 302 and A.app.test_client().get("/theme/dark").status_code == 302  # signed out: home
if shutil.which("node"):  # the Theme pages' scripts: they parse, and in node (boot script first, fake storage and <html>) preview and pick
    import json
    for page_html in (tp, *theme_lists.values()):
        for js in re.findall(r"<script>(.*?)</script>", page_html, re.S):
            (tmp / "inline.js").write_text(js)
            r = subprocess.Popen(["node", "--check", str(tmp / "inline.js")], stderr=subprocess.PIPE, text=True)
            assert r.wait() == 0, r.stderr.read()
    (tmp / "theme-run.js").write_text("""const vm=require("vm"),fs=require("fs"),[boot,pg]=[2,3].map(i=>fs.readFileSync(process.argv[i],"utf8"));
const out=JSON.parse(process.argv[4]).map(([store,steps])=>{let at={},meta={content:""},ls=Object.assign(Object.create({removeItem(k){delete this[k]}}),store);
 let ctx={localStorage:ls,window:{},matchMedia:()=>({matches:false,addEventListener(){}}),addEventListener(){},
  document:{querySelector:()=>meta,querySelectorAll:()=>[],currentScript:null,documentElement:{setAttribute:(k,v)=>at[k]=v,classList:{toggle(){}}}}};
 vm.createContext(ctx);vm.runInContext(boot,ctx);vm.runInContext(pg,ctx);let seen=[at["data-theme"]];
 for(const s of steps){vm.runInContext(s,ctx);seen.push(at["data-theme"])}return [seen,{...ls}]});console.log(JSON.stringify(out))""")
    (tmp / "boot.js").write_text(re.search(r"<script>(/\* F18 themes.*?)</script>", tp, re.S).group(1))
    for page_html, cases in [
        (theme_lists["dark"], [  # (stored, calls) -> (data-theme after load and after each call, stored after)
            ({"mode": "light"}, ["themeSet('darkTheme','nord')", "themeTone=null;theme()"], ["dark", "dark", "dark"], {"mode": "dark", "darkTheme": "nord"}),
            ({"mode": "dark", "darkTheme": "linen"}, ["themeSet('darkTheme','oled')"], ["dark", "dark"], {"mode": "dark", "darkTheme": "oled"})]),
        (theme_lists["light"], [  # the light list previews light on a dark Mode; picking there switches Mode, and the old key goes
            ({"mode": "dark", "dark": "1"}, ["themeSet('lightTheme','sepia')"], ["light", "light"], {"mode": "light", "lightTheme": "sepia"})]),
        (tp, [  # Theme itself previews nothing; Mode's segments store it and drop the pre-F18 key
            ({"dark": "1"}, ["themeSet('mode','auto')", "themeSet('mode','dark')"], ["dark", "light", "dark"], {"mode": "dark"})])]:
        (tmp / "page.js").write_text(re.search(r"<script>(/\* F20 Settings > Theme.*?)</script>", page_html, re.S).group(1))
        tproc = subprocess.Popen(["node", str(tmp / "theme-run.js"), str(tmp / "boot.js"), str(tmp / "page.js"), json.dumps([c_[:2] for c_ in cases])],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        tout, terr = tproc.communicate()
        assert tproc.returncode == 0, terr
        for (t_store, t_calls, t_seen, t_stored), t_got in zip(cases, json.loads(tout)):  # (names of their own: k, s and p are used further down)
            assert t_got == [t_seen, t_stored], (t_store, t_calls, t_got)
assert html.index("data-palette") < html.index("<style>"), "the boot script runs before the CSS, so the first paint has the theme"
assert ":root,html[data-theme=light][data-palette=classic]{" in html and "html.dark,html[data-theme=dark][data-palette=gunmetal]{" in html
assert "base64," in A.PALETTES["sepia"][3] and "#c4a77d" in __import__("base64").b64decode(A.PALETTES["sepia"][3].split("base64,")[1].split('"')[0]).decode()
if shutil.which("node"):  # the boot script itself, in node with a fake localStorage, phone appearance, <html> and theme-color meta
    (tmp / "boot.js").write_text(re.search(r"<script>(/\* F18 themes.*?)</script>", html, re.S).group(1))
    (tmp / "boot-run.js").write_text("""const vm=require("vm"),boot=require("fs").readFileSync(process.argv[2],"utf8");
console.log(JSON.stringify(JSON.parse(process.argv[3]).map(([store,dark,sa])=>{let at={},cls=new Set(),meta={content:""};
 vm.runInNewContext(boot,{localStorage:store,window:sa=="nav"?{navigator:{standalone:true}}:{},
  matchMedia:q=>({matches:q.includes("display-mode")?sa=="mq":dark,addEventListener(){}}),document:{querySelector:()=>meta,
  documentElement:{setAttribute:(k,v)=>at[k]=v,classList:{toggle:(c,on)=>(on?cls.add(c):cls.delete(c),on)}}}});
 return [at["data-theme"],at["data-palette"],cls.has("dark"),meta.content]})))""")
    cases = [  # (localStorage, phone dark) -> (data-theme, data-palette, .dark, theme-color)
        ({}, False, "light", "classic", "#4f698b"),  # nothing stored: Automatic, each tone's default (THEME_DEFAULT)
        ({}, True, "dark", "gunmetal", "#5f656f"),  # F35: Gunmetal, not OLED Black
        ({"mode": "dark", "darkTheme": "oled"}, True, "dark", "oled", "#000"),  # a stored OLED Black stays
        ({"dark": "1"}, False, "dark", "gunmetal", "#5f656f"),  # the old Dark Mode switch on: Mode Dark
        ({"dark": "0"}, True, "light", "classic", "#4f698b"),  # and off: Mode Light, even on a dark phone
        ({"mode": "dark", "darkTheme": "nord"}, False, "dark", "nord", "#2e3440"),
        ({"mode": "light", "lightTheme": "sepia", "dark": "1"}, True, "light", "sepia", "#7a5c36"),  # a picked Mode wins over the old key
        ({"mode": "auto", "lightTheme": "solarized", "darkTheme": "gunmetal"}, True, "dark", "gunmetal", "#5f656f"),
        ({"mode": "auto", "lightTheme": "solarized", "darkTheme": "gunmetal"}, False, "light", "solarized", "#2a74a8"),
        ({"mode": "bogus", "darkTheme": "bogus", "dark": "1"}, False, "dark", "gunmetal", "#5f656f"),  # unknown values fall back
        ({"mode": "light", "lightTheme": "nord"}, False, "light", "classic", "#4f698b"),  # a dark theme's name isn't a light theme
    ] + [({"mode": t, f"{t}Theme": n}, False, t, n, A.PALETTES[n][2]) for t, ns in A.THEMES.items() for n in ns]
    import json
    p = subprocess.Popen(["node", str(tmp / "boot-run.js"), str(tmp / "boot.js"), json.dumps([[s, d] for s, d, *_ in cases])], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = p.communicate()
    assert p.returncode == 0, err
    # B39: theme-color is #000 whatever the palette, in a Safari tab too (the palette colours in cases are no longer used)
    for (s, d, tone, pal, color), got in zip(cases, json.loads(out)):
        assert got == [tone, pal, tone == "dark", "#000"], (s, d, got)
    # B37: in the Home Screen app (iOS's navigator.standalone, or display-mode standalone) theme-color is black whatever the palette,
    # so iOS 26 keeps the status bar opaque black as iFizBox's
    sa_cases = [({}, False, "nav"), ({"mode": "light", "lightTheme": "sepia"}, False, "mq"), ({}, True, "nav"), ({"mode": "dark", "darkTheme": "nord"}, False, "mq")]
    p = subprocess.Popen(["node", str(tmp / "boot-run.js"), str(tmp / "boot.js"), json.dumps(sa_cases)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = p.communicate()
    assert p.returncode == 0, err
    for (s, d, sa), got in zip(sa_cases, json.loads(out)):
        assert got[3] == "#000", (s, d, sa, got)
    assert [g[1] for g in json.loads(out)] == ["classic", "sepia", "gunmetal", "nord"], "the page itself keeps its palette"
# B39: every static theme-color tag (the home page head and the invite preview's) is #000, and no palette colour is left in the boot script
for head in (A.PAGE, A.PREVIEW_PAGE, html):
    assert re.findall(r"<meta name=theme-color content=\"([^\"]*)\">", head) == ["#000"], re.findall(r"theme-color content=\S+", head)
assert "THEME_COLORS" not in A.THEME_BOOT and "standalone" not in A.THEME_BOOT
assert not [n for n, p in A.PALETTES.items() if p[2] != "#000" and p[2] in A.THEME_BOOT]

# F22: signing your own IPA is gone: no route, and its old storage (signed/custom/) is cleared at start
import io
assert c.post("/sign", data={"url": "https://gh/t.ipa"}).status_code in (404, 405)
(tmp / "signed" / "custom").mkdir(); (tmp / "signed" / "custom" / "0123abcd.ipa").write_bytes(b"x")
A.drop_old_custom_signs(); assert not (tmp / "signed" / "custom").exists()
# C2: SideDrop doesn't track installs or offer updates. Every Apps row offers GET (arming to INSTALL), whatever this iPhone did before;
# no Update badge or row, no Apps tab count, no hold sheet, and the old routes are gone
def apps_tab(h): return re.search(r"<section class=page id=t-apps .*?</section>", h, re.S).group(0)
import json as _json
def signed_plain(short, build):  # written as signed (the stubbed zsign always outputs Demo)
    with zipfile.ZipFile(tmp / "signed" / "Plain.ipa", "w") as z:
        z.writestr("Payload/Plain.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": "com.me.plain", "CFBundleVersion": build, "CFBundleShortVersionString": short, "CFBundleName": "Plain"}))
signed_plain("1.0", "1")
for route in ("/installed", "/installed/mark", "/push"):
    assert c.post(route, data={"name": "Plain", "do": "installed"}).status_code == 404, route
assert c.get("/sw.js").status_code == 404
for gone in ("installed_lock", "INSTALLED", "installed", "mark_csrf", "mark_installed", "mark_app", "push_subscribe", "notify_upgrades", "pending",
             "signed_versions", "vapid_public", "PUSH", "VAPID", "resign_and_notify", "service_worker"):
    assert not hasattr(A, gone), gone
signed_plain("1.1", "2"); html = c.get("/").data.decode(); t_apps = apps_tab(html)
assert re.search(r'<a class=get data-arm=GET data-app="Plain" aria-label="Install Plain" href="itms-services://[^"]+" onclick="return arm\(this\)">GET</a>', t_apps)
assert '<button type=button class=get data-app="Demo" aria-expanded=false onclick="steps(this)">GET</button>' in t_apps, "an app with files: GET unfolds its steps"
for gone in ("UPDATE", "INSTALLED", "Update available", "class=badge", "class=upn", "row up", ".get.upd", "get upd", "mkSheet", "mkItems", "mkState", "/installed",
             "navR", "pushSw", "pushAsk", "Update Alerts", "vapid", "serviceWorker", "REINSTALL", ".held"):
    assert gone not in html, gone
assert re.search(r'href=#apps><svg[^>]*>.*?</svg>Apps</a>', html), "the Apps tab has no count"
assert 'function arm(b){if(b.classList.contains("go")){tapped();' in html and "function tapped(){setTimeout(devMaybe,1500)}" in html
if shutil.which("node"):  # the GET button's arming (F27 Also), in node with a fake button: GET arms as a green INSTALL, the second tap installs
    js = "\n".join(re.search(r"^function " + f + r"\(.*$", html, re.M).group(0) for f in ("morph", "disarm", "arm"))
    (tmp / "c2.js").write_text(js + """
let taps=0;function tapped(){taps++}function setTimeout(){}
const c=new Set(),b={dataset:{arm:"GET",app:"Plain"},textContent:"GET",offsetWidth:40,style:{},classList:{contains:x=>c.has(x),add:x=>c.add(x),remove:x=>c.delete(x)}};
const document={querySelectorAll:()=>[]};const r1=arm(b),l1=b.textContent,g1=c.has("go"),t1=taps,r2=arm(b);
console.log(JSON.stringify([r1,l1,g1,t1,r2,taps]))""")
    p = subprocess.Popen(["node", str(tmp / "c2.js")], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)  # subprocess.run is zsign's stub
    out, err = p.communicate()
    assert p.returncode == 0, err
    assert _json.loads(out) == [False, "INSTALL", True, 0, True, 1], out
(tmp / "signed" / "Plain.ipa").unlink()
# admin: separate password, CSRF, lockout; lists devices and disables one
plain = A.app.test_client()
assert plain.get("/admin").status_code == 302 and plain.post("/admin/device").status_code == 403
assert b"Admin password" in c.get("/admin").data and c.post("/admin/device", data={"id": "D1", "status": "DISABLED"}).status_code == 403
assert b"Wrong admin password" in c.post("/admin", data={"password": "nope"}).data
patched, devs = [], [{"id": "D1", "attributes": {"name": "Sam <b>", "udid": "00008130-AAAA", "status": "ENABLED", "addedDate": "2026-11-03T10:00:00.000+0000", "model": "iPhone 15"}}]
A.asc = lambda m, path, **kw: (patched.append((m, path, kw)), {"data": devs if m == "GET" and path == "/devices" and "filter[udid]" not in kw.get("params", {}) else []})[1]
recorder = A.asc
assert c.post("/admin", data={"password": "admin-pass-also-long"}).status_code == 302
# F10: Manage is a menu that asks Apple nothing, so it opens at once with Apple hanging or down; each row pushes its page
hang = threading.Event()
def slow_asc(*a, **k):
    hang.wait(5); raise RuntimeError("App Store Connect GET /devices: timed out")
down = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("App Store Connect GET /devices: 500"))
A.asc = slow_asc
t0 = time.monotonic(); html = c.get("/admin").data.decode()
assert time.monotonic() - t0 < 1, "Manage waited on Apple"
for p in ("iphones", "signing", "passwords", "invites", "files", "sources", "ifizbox"):
    assert f"href=/admin/{p} data-push" in html, p
assert html.count("<img class=rico src=\"data:image/svg+xml,%3Csvg") == 9 and "Files for Friends" in html and "App Sources" in html
# F26 Manage: Friends (iPhones N of 100, Invite Friends, Passwords), Signing (Certificate, Profile), Apps (App Sources, Files for Friends,
# iFizBox), each with its footer; the rows push the same pages as before
assert re.findall(r"<h3 class=hdr>(\w+)</h3>", html) == ["Friends", "Signing", "Apps"] and re.findall(r'class="g mg2" id=(m\w+)>', html) == ["mFriends", "mSigning", "mApps"]
grp = lambda g: html[html.index(f"id={g}>"):].split("<p class=ftr>")[0]
assert re.findall(r"<div>(\w[\w ]*)", grp("mFriends")) == ["iPhones", "Invite Friends", "Passwords"] and "<div>iPhones</div><span class=val>1 of 100</span>" in grp("mFriends")
assert re.findall(r"<div>(\w[\w ]*)", grp("mSigning")) == ["Certificate", "Profile"] and "<small>Ad Hoc" in grp("mSigning") and "capabilit" in grp("mSigning")
assert "<span class=val>1 iPhone</span>" in grp("mSigning") and grp("mSigning").count("href=/admin/signing data-push") == 2
assert re.findall(r"<div>(\w[\w ]*)", grp("mApps")) == ["App Sources", "Your IPAs", "Files for Friends", "iFizBox"] and "<span class=val>0</span>" in grp("mApps")
assert "<div>Your IPAs</div><span class=val>1</span>" in grp("mApps")  # F43: Demo.ipa, dropped in apps/ with no source marker
for ftr in ("Who can sign in, and the links that let a friend register one iPhone.", "Made again by itself when an iPhone registers. Apps keep their own bundle IDs and notifications.",
            "The apps on the Apps tab come from these sources and your IPAs, signed for every registered iPhone and Apple TV."):
    assert f"<p class=ftr>{ftr}</p>" in html, ftr
st = (h := c.get("/").data.decode())[h.index("id=t-settings"):]; st = st[:st.index("</section>")]  # the admin's Settings: the Manage row, second
assert re.findall(r'<div class="g[^"]*" id=(s\w+)>', st) == ["sThis", "sTV", "sManage", "sTheme", "sHome", "sHelp"]  # F45: Apple TV too
assert '<a class="row mrow" href=#appletv onclick="go(\'appletv\');return false">' + str(A.row_icon("appleTV")) + "<div>Apple TV</div></a>" in st  # F48: a shortcut to the Apple TV tab
assert "href=/apple-tv data-push" not in st
assert '<a class="row mrow" href=/admin data-push>' + str(A.row_icon("manage")) + "<div>Manage</div></a>" in st
assert "Only you see this" not in st and A.ROW_ICONS["manage"][0] == "#f08b1d"  # F29: no hint under the admin's group
# F29: the admin's group is titled Admin Settings (Manage, then Share pushing Invite Friends' links); Theme's group is Preferences
assert re.findall(r"<h3 class=hdr>([^<]+)</h3>", st) == ["Admin Settings", "Preferences"] and "This iPhone</h3>" not in st
assert re.findall(r"<div>(\w[\w ]*)</div>", st[st.index("id=sManage"):st.index("id=sTheme")]) == ["Manage", "Share"]
assert '<a class="row mrow" href=/admin/invites data-push id=shareRow>' + str(A.row_icon("share")) + "<div>Share</div></a>" in st
assert st.index("Admin Settings") < st.index("id=sManage") < st.index("Preferences") < st.index("id=sTheme")
assert "Admin Login" not in st and "id=adminRow" not in st  # B19: an admin keeps Admin Settings, no login row
assert A.tile_svg("general").startswith('<svg xmlns="http://www.w3.org/2000/svg" width="29" height="29"') and 'fill="#8c9097"' in A.tile_svg("general")
t0 = time.monotonic(); html = c.get("/admin/iphones").data.decode()  # nothing saved yet: the loading row, and the refresh's script
assert time.monotonic() - t0 < 1 and "Loading from Apple…" in html and "/admin/devices.json" in html and "No iPhones" not in html
hang.set()
A.asc = down
assert c.get("/admin").status_code == 200
j = c.get("/admin/devices.json").get_json()
assert not j["ok"] and "didn't answer" in j["html"] and "500" in j["error"]
A.asc = recorder
j = c.get("/admin/devices.json").get_json()
assert j["ok"] and j["devices"][0]["name"] == "Sam <b>" and j["devices"][0]["added"] == "2026-11-03"
assert "Sam &lt;b&gt;" in j["html"] and "this iPhone" in j["html"] and "1 of 100 slots used. Disabled iPhones still count" in j["html"]
assert "Loading from Apple" not in j["html"] and "Delete" not in j["html"] and A.load_json(A.DEVICES)["data"] == devs  # saved for next time
A.asc = down  # the saved list shows at once, Apple down or not, under a loading row that the refresh replaces
html = c.get("/admin/iphones").data.decode()
assert "Sam &lt;b&gt;" in html and "Loading from Apple…" in html and 'data-id="D1"' in html and " checked " in html
assert "<div>iPhones</div><span class=val>1 of 100</span>" in c.get("/admin").data.decode()  # the menu's count is the saved list's
html = c.get("/admin/iphone/D1").data.decode()
assert "iPhone 15" in html and "Nov 3, 2026" in html and "Last Used</div><span class=val>Today · this iPhone" in html and "00008130-AAAA" in html and "this iPhone" in html
assert "Rename" in html and b"isn't in the saved list" in c.get("/admin/iphone/NOPE").data
csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
A.asc = recorder
assert c.post("/admin/device", data={"id": "D1", "status": "DISABLED", "csrf": "x"}).status_code == 403
assert c.post("/admin/device", data={"id": "../x", "status": "DISABLED", "csrf": csrf}).status_code == 400
resign_all_real, dev_resigns = A.resign_all, []
A.resign_all = lambda: dev_resigns.append(1)
j = c.post("/admin/device", data={"id": "D1", "status": "DISABLED", "csrf": csrf, "json": "1"}).get_json()
assert j["ok"] and "Disabled</h3>" not in j["html"] and 'class="row drow off"' in j["html"] and 'data-id="D1"' in j["html"] and " checked " not in j["html"]
# F11: one list, newest first; a turned-off iPhone keeps its place, greyed with its switch off, under the same slots footer
with A.app.test_request_context():
    mix = [{"id": i, "attributes": {"name": i, "status": s, "addedDate": f"2026-11-0{n}T10:00:00.000+0000"}}
           for i, s, n in (("OLD", "ENABLED", 1), ("NEW", "ENABLED", 3), ("MID", "DISABLED", 2))]
    h = A.device_list_html(A.device_rows(mix))
assert h.count("<div class=g>") == 1 and "Disabled</h3>" not in h and "3 of 100 slots used" in h
assert h.index('data-id="NEW"') < h.index('data-id="MID"') < h.index('data-id="OLD"')
assert h.count('class="row drow off"') == 1 and h.index('class="row drow off"') < h.index('data-id="MID"') < h.index('class="row drow"><a class=dl href="/admin/iphone/OLD"')
assert ("PATCH", "/devices/D1") in [(m, p) for m, p, _ in patched] and A.load_json(A.DEVICES)["data"][0]["attributes"]["status"] == "DISABLED"
deadline = time.monotonic() + 5
while not dev_resigns and time.monotonic() < deadline: threading.Event().wait(.01)
assert dev_resigns, "turning an iPhone off makes a new profile and signs again, in the background"
assert c.post("/admin/device", data={"id": "D1", "status": "ENABLED", "csrf": csrf}).location == "/admin/iphones"  # without JS
A.asc = down
r = c.post("/admin/device", data={"id": "D1", "status": "DISABLED", "csrf": csrf, "json": "1"})
assert r.status_code == 502 and "500" in r.get_json()["error"] and A.load_json(A.DEVICES)["data"][0]["attributes"]["status"] == "ENABLED"
assert b"didn&#39;t rename" in c.post("/admin/iphone/D1", data={"csrf": csrf, "name": "x"}).data
A.asc = recorder
assert b"1 to 50 characters" in c.post("/admin/iphone/D1", data={"csrf": csrf, "name": "  "}).data
assert c.post("/admin/iphone/D1", data={"csrf": "x", "name": "y"}).status_code == 403
r = c.post("/admin/iphone/D1", data={"csrf": csrf, "name": "  Sam's   phone "})
assert r.location == "/admin/iphone/D1?done=renamed"
assert ("PATCH", "/devices/D1", {"data": {"type": "devices", "id": "D1", "attributes": {"name": "Sam's phone"}}}) in [(m, p, kw.get("json")) for m, p, kw in patched]
html = c.get(r.location).data.decode()
assert "Renamed." in html and "Sam&#39;s phone" in html and A.load_json(A.DEVICES)["data"][0]["attributes"]["name"] == "Sam's phone"
A.resign_all = resign_all_real
for p in ("/admin/iphones", "/admin/iphone/D1", "/admin/signing", "/admin/passwords", "/admin/files", "/admin/sources", "/admin/ifizbox"):
    assert plain.get(p).location == "/" and A.app.test_client().get(p).status_code == 302
assert plain.get("/admin/devices.json").status_code == 403
# passwords set in .env are changed here only after the page's confirm (F12, tested in full at the end)
assert b"Set in .env" in c.get("/admin/passwords").data and b"Confirm replacing" in c.post("/admin/passwords", data={"csrf": csrf, "password": "x" * 9}).data
assert A.password_ok("hunter2-but-longer") and not A.password_ok("x" * 9)
A.asc = fake_asc
locked = A.app.test_client(); locked.post("/login", data={"password": "hunter2-but-longer"})
for _ in range(5): locked.post("/admin", data={"password": "nope"})
assert b"Too many wrong passwords" in locked.post("/admin", data={"password": "admin-pass-also-long"}).data
A.admin_fails.clear()

# admin through the friends' login link: Manage edits sources (saved in the data folder, the repo copy stays the default),
# uploads a file friends see and can fetch without a login, and replaces the signing files; a friend gets neither Manage nor its posts
boss = A.app.test_client()
r = boss.get("/?password=admin-pass-also-long")
assert r.status_code == 302 and r.location == "/"
html = boss.get("/").data.decode()
assert "href=/admin data-push" in html and "Register iPhone" in html
assert "push(a.href,{},a,!!L)" in html and 'L.querySelectorAll(".page script")' in html  # Manage's rows push over Manage; their scripts run
html = boss.get("/admin").data.decode()
assert "Files for Friends" in html and "Admin password" not in html
assert "iFizBox&#39;s starting sources" in boss.get("/admin/ifizbox").data.decode() and "Sources" in boss.get("/admin/sources").data.decode()
html = boss.get("/admin/signing").data.decode()
assert "Choose Signing Files" in html and "Upload cert.p12 Instead" in html and "Make New Certificate" in html and "Choose API Key" in html
csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
synced = []
A.sync_sources = lambda: synced.append(list(A.SOURCES))
repo_mirror = (Path(A.__file__).parent / "mirror-sources.txt").read_text()
r = boss.post("/admin/config", data={"csrf": csrf, "name": "mirror-sources.txt", "text": "https://src.test/a.json com.a.b\r\n"})
assert r.location == "/admin/sources?done=sources" and (tmp / "config" / "mirror-sources.txt").read_text() == "https://src.test/a.json com.a.b\n"
assert A.SOURCES == [("https://src.test/a.json", ["com.a.b"], False)] + [s for s in A.SOURCES if s[2]]
assert (Path(A.__file__).parent / "mirror-sources.txt").read_text() == repo_mirror  # the repo file is untouched
assert "src.test/a.json" in boss.get("/admin/sources").data.decode() and "Use Default" in boss.get("/admin/sources").data.decode()
assert f"<span class=val>{1 + len(A.read_sources('third-party-sources.txt'))}</span>" in boss.get("/admin").data.decode().split("App Sources")[1][:40]  # the menu counts the sources
boss.post("/admin/config", data={"csrf": csrf, "name": A.IFIZBOX_SOURCES, "text": "https://one.test/s.json\nhttps://two.test/s.json"})
assert A.read_urls(A.IFIZBOX_SOURCES) == ["https://one.test/s.json", "https://two.test/s.json"]
assert b"isn&#39;t a JSON object" in boss.post("/admin/config", data={"csrf": csrf, "name": A.IFIZBOX_SETTINGS, "text": "[1]"}).data
boss.post("/admin/config", data={"csrf": csrf, "name": A.IFIZBOX_SETTINGS, "text": '{"theme": "dark"}'})
import gzip, base64, json
link_d = A.ifizbox_transfer().split("d=")[1]
payload = json.loads(gzip.decompress(base64.urlsafe_b64decode(link_d + "=" * (-len(link_d) % 4))))
assert payload["sources"] == ["https://one.test/s.json", "https://two.test/s.json"] and payload["settings"] == {"theme": "dark"}
assert boss.post("/admin/config", data={"csrf": csrf, "name": "../secret.key", "text": "x"}).status_code == 400
r = boss.post("/admin/config", data={"csrf": csrf, "name": "mirror-sources.txt", "text": "", "reset": "1"})
assert r.location == "/admin/sources?done=default" and not (tmp / "config" / "mirror-sources.txt").exists()
assert [u for u, _, t in A.SOURCES if not t] == [u for u, _ in A.read_sources("mirror-sources.txt")]
r = boss.post("/admin/files", data={"csrf": csrf, "files": [(io.BytesIO(b"hello friends"), "notes v2.txt"), (io.BytesIO(b"x"), "../.hidden")]},
              content_type="multipart/form-data")
assert r.location == "/admin/files?done=files" and "notes v2.txt" in boss.get(r.location).data.decode() and (tmp / "files" / "notes v2.txt").read_bytes() == b"hello friends"
assert sorted(p.name for p in (tmp / "files").iterdir()) == ["hidden", "notes v2.txt"]  # no paths, no dotfiles
# F13: the page's background upload (json=1) answers JSON with the file's row; picking files is enough (no Upload button)
r = boss.post("/admin/files", data={"csrf": csrf, "json": "1", "files": [(io.BytesIO(b"big" * 1000), "disc.iso")]}, content_type="multipart/form-data")
assert r.status_code == 200 and r.json["name"] == "disc.iso" and r.json["size"] == 3000, r.data
assert 'data-file="disc.iso"' in r.json["html"] and "3.0 kB" in r.json["html"] and "DELETE" in r.json["html"] and csrf in r.json["html"]
assert (tmp / "files" / "disc.iso").read_bytes() == b"big" * 1000 and not (tmp / "files" / ".disc.iso.part").exists()
r = boss.post("/admin/files", data={"csrf": csrf, "json": "1"}, content_type="multipart/form-data")
assert r.status_code == 400 and r.json["error"], r.data
html = boss.get("/admin/files").data.decode()
assert "upAdd(this)" in html and "window.upQ" in html and "upload.onprogress" in html and 'textContent="CANCEL"' in html and "j.x.abort()" in html and "<noscript><button>Upload</button></noscript>" in html
(tmp / "files" / "disc.iso").unlink()
friend = A.app.test_client(); friend.get("/?password=hunter2-but-longer")
html = friend.get("/").data.decode()
assert "notes v2.txt" in html and "href=/admin data-push>" not in html, "a friend sees the file and not Manage"
# F14: a file brings the Files tab back (before Settings), with the file's row there and not on the Apps tab
assert re.findall(r"<a href=#(\w+)><svg", html) == ["apps", "ifizbox", "files", "settings"] and "id=t-appletv" not in html  # F48: no Apple TV tab for a friend
bh = boss.get("/").data.decode()  # F48: the admin's Apple TV tab, before Settings: 5 tabs with Files, the most the bar holds
assert re.findall(r"<a href=#(\w+)><svg", bh) == ["apps", "ifizbox", "files", "appletv", "settings"] and "id=t-appletv" in bh
assert re.search(r"\.tabs\{position:fixed;[^}]*display:grid;grid-auto-flow:column;grid-auto-columns:1fr;", bh)  # one equal column a tab, however many
assert len(re.findall(r"<a href=#\w+><svg", bh[bh.index("<nav class=tabs"):bh.index("</nav>", bh.index("<nav class=tabs"))])) == 5
t_apps, t_files = (re.search(rf"<section class=page id=t-{t} .*?</section>", html, re.S).group(0) for t in ("apps", "files"))
assert "notes v2.txt" in t_files and "notes v2.txt" not in t_apps and "Files</h3>" not in t_apps
dl = re.search(r'href="(https://x\.test/f/notes%20v2\.txt\?[^"]+)"', html).group(1).replace("&amp;", "&")
assert A.app.test_client().get(path_qs(dl)).data == b"hello friends"  # no login needed, like the app files
# B38: each Files row has a DOWNLOAD button like the Apps ones, opening in Safari (xdl, a new page, no download attribute, which made the
# Home Screen app read the whole file); the file comes as octet-stream + attachment so Safari prompts, not previews, and Range still works
assert re.search(r'<div class=row><div>notes v2\.txt<small>[^<]*</small></div>\n<a class="get blue xdl" href="https://x\.test/f/notes%20v2\.txt\?[^"]+" target=_blank aria-label="Download notes v2\.txt">DOWNLOAD</a>\n<button type=button class="get fshr" data-link="https://x\.test/f/notes%20v2\.txt\?[^"]+" data-name="notes v2\.txt" onclick="fileShare\(this\)" aria-label="Share notes v2\.txt">SHARE</button></div>', t_files)
# F54: SHARE carries the same signed link: it downloads with no session, a tampered signature is refused
shr = re.search(r'data-link="(https://x\.test/f/notes%20v2\.txt\?[^"]+)"', t_files).group(1).replace("&amp;", "&")
assert A.app.test_client().get(path_qs(shr)).data == b"hello friends"
assert A.app.test_client().get(path_qs(re.sub(r"s=\w+", "s=" + "0" * 32, shr))).status_code == 403
assert "window.fileShare=" in t_files and "navigator.share({" in t_files and "clipboard.writeText(u)" in t_files
assert "<a class=row" not in t_files and " download" not in t_files
r = A.app.test_client().get(path_qs(dl)); assert r.headers["Content-Type"] == "application/octet-stream" and r.headers["Content-Disposition"].startswith("attachment")
r = A.app.test_client().get(path_qs(dl), headers={"Range": "bytes=6-12"}); assert r.status_code == 206 and r.data == b"friends"
# the Home Screen app sends a.xdl to Safari itself: x-safari-https:// (iOS 17+), else window.open; a Safari tab keeps target=_blank
xdl_js = re.search(r"<script>/\* B38: download links.*?</script>", html, re.S).group(0)
assert 'closest("a.xdl")' in xdl_js and 'location.href="x-safari-"+a.href' in xdl_js and 'window.open(a.href,"_blank")' in xdl_js and "navigator.standalone" in xdl_js
if shutil.which("node"):  # the handler itself: (standalone, iOS major) -> where the link goes
    (tmp / "xdl.js").write_text(xdl_js[len("<script>"):-len("</script>")])
    (tmp / "xdl-run.js").write_text("""const vm=require("vm"),src=require("fs").readFileSync(process.argv[2],"utf8");
console.log(JSON.stringify(JSON.parse(process.argv[3]).map(([sa,ua])=>{let h,out={went:null,prevented:false};
 const ctx={document:{addEventListener:(t,f)=>h=f},navigator:{standalone:sa,userAgent:ua},matchMedia:()=>({matches:false}),
  location:{set href(u){out.went=u}},window:{open:u=>out.went="open:"+u}};vm.runInNewContext(src,ctx);
 const a={href:"https://x.test/f/a.zip?e=1&s=2"};h({target:{closest:s=>s=="a.xdl"?a:null},preventDefault:()=>out.prevented=true});return out})))""")
    ua = lambda v: f"Mozilla/5.0 (iPhone; CPU iPhone OS {v}_1 like Mac OS X) AppleWebKit/605.1.15"
    p = subprocess.Popen(["node", str(tmp / "xdl-run.js"), str(tmp / "xdl.js"), json.dumps([[True, ua(26)], [True, ua(17)], [True, ua(15)], [False, ua(26)]])],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = p.communicate(); assert p.returncode == 0, err
    assert json.loads(out) == [{"went": "x-safari-https://x.test/f/a.zip?e=1&s=2", "prevented": True}] * 2 + [
        {"went": "open:https://x.test/f/a.zip?e=1&s=2", "prevented": True}, {"went": None, "prevented": False}], out
assert A.app.test_client().get("/f/notes%20v2.txt").status_code == 403
assert b"Admin password" in friend.get("/admin").data  # a friend's Manage is only the old unlock form
for url, data in (("/admin/config", {"name": "mirror-sources.txt", "text": "https://evil.test/x.json"}), ("/admin/files", {}),
                  ("/admin/files/delete", {"name": "notes v2.txt"}), ("/admin/signing", {})):
    assert friend.post(url, data=dict(data, csrf=csrf)).status_code == 403
    assert boss.post(url, data=dict(data, csrf="wrong")).status_code == 403
assert (tmp / "files" / "notes v2.txt").exists() and not (tmp / "config" / "mirror-sources.txt").exists()
assert boss.post("/admin/files/delete", data={"csrf": csrf, "name": "../secret.key"}).status_code == 404
assert boss.post("/admin/files/delete", data={"csrf": csrf, "name": "hidden"}).location == "/admin/files?done=deleted" and not (tmp / "files" / "hidden").exists()
# new signing files, the same upload as the setup screen; a new certificate means a new profile and every app signed again
from cryptography.hazmat.primitives.serialization import pkcs12 as P12x
def dist_cert(cn="Apple Distribution: Sam Test (TEAM123456)", days=365, key=k):
    """A self-made certificate named like Apple's, valid for days from now (negative: already expired)."""
    nm, now = X.Name([X.NameAttribute(X.oid.NameOID.COMMON_NAME, cn)]), datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
    start = now +datetime.timedelta(days=min(days, 0) - 400)
    return X.CertificateBuilder().subject_name(nm).issuer_name(nm).public_key(key.public_key()).serial_number(X.random_serial_number()) \
        .not_valid_before(start).not_valid_after(now + datetime.timedelta(days=days)).sign(k, H.SHA256())
dcrt = dist_cert()
# certificate checks (F4): each bad .p12 is refused at upload with its own message and the saved one stays
p12_of = lambda crt_, pw=b"pw", key=k: P12x.serialize_key_and_certificates(b"sd", key, crt_, None, S.BestAvailableEncryption(pw))
assert A.cert_problems(p12_of(dcrt), "pw") == []
assert A.cert_problems(p12_of(dcrt), "nope") == [("error", "The password doesn't open cert.p12.")]
assert "expired on" in A.cert_problems(p12_of(dist_cert(days=-3)), "pw")[0][1]
assert [l for l, _ in A.cert_problems(p12_of(dist_cert(days=12)), "pw")] == ["warning"] and "12 days" in A.cert_problems(p12_of(dist_cert(days=12)), "pw")[0][1]
assert "development certificate" in A.cert_problems(p12_of(dist_cert("Apple Development: Sam Test (X)")), "pw")[0][1]
assert "not an Apple Distribution" in A.cert_problems(p12_of(crt), "pw")[0][1]
assert "not its private key" in A.cert_problems(p12_of(dcrt, key=None), "pw")[0][1]
before = A.P12.read_bytes()
for blob, pw, says in ((p12_of(dcrt), "wrong", b"didn&#39;t open"), (p12_of(dist_cert(days=-3)), "pw", b"The certificate expired on"),
                       (p12_of(crt), "pw", b"not an Apple Distribution certificate")):
    r = boss.post("/admin/signing", data={"csrf": csrf, "p12_password": pw, "files": [(io.BytesIO(blob), "cert.p12")]}, content_type="multipart/form-data")
    assert says in r.data and A.P12.read_bytes() == before, says
# Apple's side: not in the account, the App ID missing, an explicit App ID without Push; a profile for another certificate
A.P12.write_bytes(p12_of(dist_cert(days=10))); A.P12_PASSWORD = "pw"
apple = {"/certificates": [], "/bundleIds": []}
A.asc = lambda m, path, **kw: {"data": apple.get(path, [])}
if A.cert_bg.get("t"): A.cert_bg["t"].join(5)  # an earlier page's background check, against the old certificate
t0 = time.monotonic(); html = boss.get("/admin").data.decode()  # Manage's banner: the local checks at once, Apple's in the background
assert time.monotonic() - t0 < 1 and "expires in 10 days" in html and '<a class="cw" href=/admin/signing data-push>' in html, html
A.cert_bg["t"].join(5)  # Apple answered: the next page has its findings too
html = boss.get("/admin").data.decode()  # the banner: the first error, and how many more Signing lists
assert '<a class="cw bad" href=/admin/signing data-push><div><p>cert.p12 isn&#39;t in your developer account' in html and "And 2 more on Signing." in html, html
html = boss.get("/admin/signing").data.decode()
assert "expires in 10 days" in html and "isn&#39;t in your developer account" in html and "The App ID com.me.* isn&#39;t" in html, html
assert html.index("isn&#39;t in your developer account") < html.index("expires in 10 days")  # errors first
assert "Apple Distribution" in html and "Sam Test (TEAM123456)" in html and "com.me.*" in html
_, mine, _ = P12x.load_key_and_certificates(A.P12.read_bytes(), b"pw")
apple["/certificates"] = [{"id": "C1", "attributes": {"serialNumber": f"{mine.serial_number:X}"}}]
apple["/bundleIds"] = [{"id": "B1", "attributes": {"identifier": "com.me.*"}}]
assert A.cert_account_problems() == []
A.BUNDLE_ID, apple["/bundleIds"] = "com.me.app", [{"id": "B2", "attributes": {"identifier": "com.me.app"}}]
assert [l for l, t in A.cert_account_problems() if "Push" in t] == ["warning"]
apple["/bundleIds/B2/bundleIdCapabilities"] = [{"attributes": {"capabilityType": "PUSH_NOTIFICATIONS"}}]
assert A.cert_account_problems() == []
prof_before = A.PROFILE.read_bytes() if A.PROFILE.exists() else None
A.PROFILE.write_bytes(plistlib.dumps({"DeveloperCertificates": [crt.public_bytes(S.Encoding.DER)]}))
assert "another certificate" in A.cert_account_problems()[0][1]
A.PROFILE.write_bytes(plistlib.dumps({"DeveloperCertificates": [mine.public_bytes(S.Encoding.DER)]}))
assert A.cert_account_problems() == []
# F26: no problems, so Manage's banner is the green one: the certificate's kind, the App ID, and Push when the profile has it
csc = A.cert_status_cached; A.cert_status_cached = lambda: []
A.PROFILE.write_bytes(plistlib.dumps({"DeveloperCertificates": [mine.public_bytes(S.Encoding.DER)], "ProvisionedDevices": ["a", "b"],
                                      "Entitlements": {"application-identifier": "TEAM.com.me.app", "aps-environment": "production", "com.apple.security.application-groups": []}}))
html = boss.get("/admin").data.decode()
assert '<a class="cw ok" href=/admin/signing data-push><div><p>Signing works: Apple Distribution, App ID com.me.app with Push</p>' in html, html[:3000]
assert "<small>Ad Hoc · Push · 2 capabilities</small>" in html and "<span class=val>2 iPhones</span>" in html and "<small>Apple Distribution: Sam Test (TEAM123456)</small>" in html
A.PROFILE.write_bytes(plistlib.dumps({"DeveloperCertificates": [mine.public_bytes(S.Encoding.DER)]}))
assert "Signing works: Apple Distribution, App ID com.me.app</p>" in boss.get("/admin").data.decode()  # no Push in the profile, none claimed
A.cert_status_cached = csc
A.PROFILE.write_bytes(prof_before) if prof_before is not None else A.PROFILE.unlink()
# revoked: Apple's OCSP responder (stubbed) says so, from the issuer fetched off the certificate's AIA
from cryptography.x509 import ocsp as O
ca_k = ec.generate_private_key(ec.SECP256R1()); ca_n = X.Name([X.NameAttribute(X.oid.NameOID.COMMON_NAME, "Fake WWDR")])
ca = X.CertificateBuilder().subject_name(ca_n).issuer_name(ca_n).public_key(ca_k.public_key()).serial_number(7) \
    .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=900)).sign(ca_k, H.SHA256())
AIA = X.oid.AuthorityInformationAccessOID
leaf = X.CertificateBuilder().subject_name(mine.subject).issuer_name(ca_n).public_key(k.public_key()).serial_number(mine.serial_number) \
    .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=200)) \
    .add_extension(X.AuthorityInformationAccess([X.AccessDescription(AIA.OCSP, X.UniformResourceIdentifier("http://ocsp.test/o")),
                                                 X.AccessDescription(AIA.CA_ISSUERS, X.UniformResourceIdentifier("http://certs.test/ca.der"))]), False) \
    .sign(ca_k, H.SHA256())
A.P12.write_bytes(p12_of(leaf))
gone_at = now - datetime.timedelta(days=2)
def fake_post(url, data=None, **kw):
    req = O.load_der_ocsp_request(data); assert url == "http://ocsp.test/o" and req.serial_number == leaf.serial_number
    resp = O.OCSPResponseBuilder().add_response(leaf, ca, H.SHA1(), O.OCSPCertStatus.REVOKED, now, None, gone_at, None) \
        .responder_id(O.OCSPResponderEncoding.HASH, ca).sign(ca_k, H.SHA256())
    return type("R", (), {"content": resp.public_bytes(S.Encoding.DER)})()
real_get, real_post = A.requests.get, A.requests.post
A.requests.get = lambda url, **kw: type("R", (), {"content": ca.public_bytes(S.Encoding.DER)})() if url == "http://certs.test/ca.der" else real_get(url, **kw)
A.requests.post = fake_post
apple["/certificates"] = []  # revoked certificates drop out of the account too; one message, the revoked one
assert [t for _, t in A.cert_account_problems()] == [f"Apple revoked this certificate on {gone_at:%b} {gone_at.day}, {gone_at.year}. Apps signed with it won't open; make a new Apple Distribution certificate."]
A.requests.get, A.requests.post = real_get, real_post  # the source sync's fake_get: OCSP now fails, which is only logged
A.asc = lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("App Store Connect GET /certificates: 500"))
assert [l for l, _ in A.cert_account_problems()] == ["warning"]
A.asc, A.BUNDLE_ID = fake_asc, "com.me.*"
import contextlib
log = io.StringIO()
with contextlib.redirect_stdout(log):
    A.log_cert_problems(A.cert_problems(p12_of(dist_cert(days=-3)), "pw"))
assert log.getvalue().startswith("certificate error: The certificate expired on"), log.getvalue()
A.P12.write_bytes(before)
p12_new = P12x.serialize_key_and_certificates(b"sd", k, dcrt, None, S.BestAvailableEncryption(b"new-p12-pw"))
resign_all_orig, resigns, A.resign_all = A.resign_all, [], lambda: resigns.append(1)
r = boss.post("/admin/signing", data={"csrf": csrf, "p12_password": "wrong", "files": [(io.BytesIO(p12_new), "cert.p12")]}, content_type="multipart/form-data")
assert b"didn&#39;t open" in r.data and A.P12.read_bytes() != p12_new and resigns == []
r = boss.post("/admin/signing", data={"csrf": csrf, "p12_password": "new-p12-pw", "bundle_id": "com.me.*", "files": [(io.BytesIO(p12_new), "cert.p12")]},
              content_type="multipart/form-data")
assert r.location == "/admin/signing?done=signing" and A.P12.read_bytes() == p12_new and A.P12_PASSWORD == "new-p12-pw" and resigns == [1]
assert b"Apps are being signed" in boss.get(r.location).data
regens, A.regen_profile = [], lambda: regens.append(1)
A.resign_all = resign_all_orig
A.resign_all(); assert regens == [1]
A.regen_profile, A.SOURCES = fake_regen, []
boss.get("/logout")
assert b'og:image content="https://x.test/static/og.png"' in A.app.test_client().get("/").data  # link preview on the login page too
assert c.get("/static/sdp1.jpg").status_code == 200  # setup screenshots served
assert A.app.test_client().post("/refresh").status_code == 403 and c.post("/refresh").status_code == 204  # Reload button
fresh = A.app.test_client(); fresh.post("/login", data={"password": "hunter2-but-longer"}); e = "/?enrolled=" + A.device_token("00008130-AAAA")
assert b"Setup Complete" in fresh.get(e).data and b"Setup Complete" not in fresh.get("/").data
assert b"Setup Complete" not in fresh.get(e).data, "a Home Screen icon saved on /?enrolled= shows it only the first time"
assert b"id=firstRun" not in fresh.get("/").data, "the splash is remembered for the phone, so the Home Screen app skips it too"
# the Home Screen app's manifest (C2: no web push any more, so no service worker)
import json
assert c.get("/manifest.webmanifest").json["display"] == "standalone"
mf = c.get("/manifest.webmanifest").json; assert (mf["name"], mf["short_name"]) == ("SideDrop", "SideDrop") and "sideload apps" in mf["description"]
assert mf["theme_color"] == "#000000", "B37: the Home Screen app's status bar is opaque black, not tinted"

# first run: no PASSWORD/ADMIN_PASSWORD in .env -> default password -> setup splash -> new passwords work, default refused
import importlib.util, io, sys
from cryptography.hazmat.primitives.serialization import pkcs12 as P12
def boot(data, **env):
    """A fresh start of the app on a data folder, with only these .env values."""
    for k in A.SETUP_KEYS + ("SECRET_KEY",):
        os.environ.pop(k, None)
    os.environ.update(DATA=str(data), PUBLIC_URL="https://x.test", **env)
    name = f"app_boot{len(sys.modules)}"
    spec = importlib.util.spec_from_file_location(name, Path(A.__file__))
    m = sys.modules[name] = importlib.util.module_from_spec(spec)
    threading.Thread.start = lambda self: None
    spec.loader.exec_module(m)
    threading.Thread.start = start
    return m
p12 = P12.serialize_key_and_certificates(b"sd", k, dcrt, None, S.BestAvailableEncryption(b"p12-secret"))
p8 = ec.generate_private_key(ec.SECP256R1()).private_bytes(S.Encoding.PEM, S.PrivateFormat.PKCS8, S.NoEncryption())
bundle = io.BytesIO()
with zipfile.ZipFile(bundle, "w") as z:
    z.writestr("certs/cert.p12", p12); z.writestr("certs/AuthKey_ABCDE12345.p8", p8)
    z.writestr("certs/password.txt", "Password: p12-secret\nissuer 69a6de7e-1111-47e3-e053-5b8c7c11a4d1\n"); z.writestr("__MACOSX/._cert.p12", b"x")
first = tmp / "first"
F = boot(first)
assert F.needs_setup() and (first / "secret.key").exists()
w = F.app.test_client()
assert b"default password, <b>sidedrop</b>" in w.get("/").data
assert "err=1" in w.post("/login", data={"password": "nope"}).location
assert w.post("/login", data={"password": "sidedrop"}).location == "/setup"
assert w.get("/").location == "/setup" and w.post("/check").status_code == 403  # the default password only opens the splash
assert b"Choose Signing Files" in w.get("/setup").data and F.app.test_client().get("/setup").location == "/"
up = lambda **f: w.post("/setup", data=dict(f, files=[(io.BytesIO(bundle.getvalue()), "signing.zip")]), content_type="multipart/form-data")
assert b"at least 8" in up(password="short", admin_password="admin-pass-x").data
assert (first / "cert.p12").read_bytes() == p12 and F.P12_PASSWORD == "p12-secret" and os.environ["ASC_KEY_ID"] == "ABCDE12345"  # kept for a retry
assert os.environ["ASC_ISSUER_ID"] == "69a6de7e-1111-47e3-e053-5b8c7c11a4d1" and (first / "asc.p8").read_bytes() == p8
assert b"App ID" in w.post("/setup", data={"password": "friends-pass", "admin_password": "admin-pass-x"}).data  # no BUNDLE_ID yet
assert b"different ones" in w.post("/setup", data={"password": "same-pass-x", "admin_password": "same-pass-x", "bundle_id": "com.me.*"}).data
bad = io.BytesIO(); zipfile.ZipFile(bad, "w").writestr("cert.p12", p12)
assert b"didn&#39;t open" in w.post("/setup", data={"password": "friends-pass", "admin_password": "admin-pass-x", "bundle_id": "com.me.*",
                                                    "files": [(io.BytesIO(bad.getvalue()), "c.zip")]}, content_type="multipart/form-data").data
r = w.post("/setup", data={"password": "friends-pass", "admin_password": "admin-pass-x", "bundle_id": "com.me.*"})
assert r.location == "/" and b"Register iPhone" in w.get("/").data and not F.needs_setup() and F.BUNDLE_ID == "com.me.*"
saved = (first / "setup.json").read_text()
assert "friends-pass" not in saved and "admin-pass-x" not in saved and "pbkdf2_sha256$" in saved
for M in (F, boot(first)):  # and after a restart
    assert M.P12_PASSWORD == "p12-secret" and M.BUNDLE_ID == "com.me.*" and os.environ["ASC_KEY_ID"] == "ABCDE12345"
    v = M.app.test_client()
    assert b"default password" not in v.get("/").data and "err=1" in v.post("/login", data={"password": "sidedrop"}).location
    assert v.get("/setup").location == "/" and b"Register iPhone" not in v.get("/").data
    assert v.post("/login", data={"password": "friends-pass"}).location == "/" and b"Register iPhone" in v.get("/").data
    assert b"Wrong admin password" in v.post("/admin", data={"password": "friends-pass"}).data
    assert v.post("/admin", data={"password": "admin-pass-x"}).location == "/admin"  # admin unlocked
    M.admin_fails.clear()
assert w.get("/setup").location == "/"  # done: the splash is gone for the one who set it up too
F.asc = fake_asc; fa = F.app.test_client(); assert fa.get("/?password=admin-pass-x").location == "/"  # the saved admin password signs in through the link too
html = fa.get("/admin/signing").data.decode(); csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
assert "App ID (BUNDLE_ID)" in html and b"doesn&#39;t look right" in fa.post("/admin/signing", data={"csrf": csrf, "bundle_id": "com.me.* x"}).data
assert fa.post("/admin/signing", data={"csrf": csrf, "bundle_id": "com.me.sideload"}).status_code == 302 and F.BUNDLE_ID == "com.me.sideload"
assert "pbkdf2_sha256$" in (first / "setup.json").read_text()  # Manage's save keeps the saved passwords
# Manage → Passwords changes the saved ones (hashed), both or one
html = fa.get("/admin/passwords").data.decode()
assert "Friends' Password" in html and "Admin Password" in html and "set in .env" not in html
pw_post = lambda **f: fa.post("/admin/passwords", data=dict(f, csrf=csrf))
assert b"Type a new password" in pw_post().data and b"at least 8" in pw_post(password="short").data
assert b"different ones" in pw_post(password="admin-pass-x").data and b"different ones" in pw_post(password="same-pass-x", admin_password="same-pass-x").data
assert b"different ones" in pw_post(admin_password="sidedrop").data and fa.post("/admin/passwords", data={"password": "friends-new-pass"}).status_code == 403
assert pw_post(password="friends-new-pass").location == "/admin/passwords?done=passwords"
assert F.password_ok("friends-new-pass") and not F.password_ok("friends-pass") and F.password_ok("admin-pass-x", admin=True)
assert pw_post(password="friends-pass", admin_password="admin-new-pass").location == "/admin/passwords?done=passwords"
assert F.password_ok("friends-pass") and F.password_ok("admin-new-pass", admin=True) and not F.password_ok("admin-pass-x", admin=True)
assert "admin-new-pass" not in (first / "setup.json").read_text() and b"Saved." in fa.get("/admin/passwords?done=passwords").data
assert pw_post(admin_password="admin-pass-x").status_code == 302  # back, for the restarts below
F.BUNDLE_ID = "com.me.*"; s = F.load_json(F.SETUP); s["bundle_id"] = "com.me.*"; F.save_json(F.SETUP, s)
assert boot(first, BUNDLE_ID="com.env.*").BUNDLE_ID == "com.env.*"  # .env still wins over the saved setup
# .env-configured start skips the splash; the default password is just a wrong one
E = boot(tmp / "envd", PASSWORD="env-pass-long", SECRET_KEY="e" * 32)
v = E.app.test_client()
assert not E.needs_setup() and b"default password" not in v.get("/").data and "err=1" in v.post("/login", data={"password": "sidedrop"}).location
assert v.post("/login", data={"password": "env-pass-long"}).location == "/" and b"Register iPhone" in v.get("/").data and E.app.test_client().get("/setup").location == "/"
assert not E.admin_enabled() and v.get("/admin").status_code == 404

# F9 setup with just the API key: a stubbed App Store Connect makes the App ID (with Push) and signs our CSR; at Apple's
# certificate limit the admin picks one to revoke, and nothing is revoked without that pick
class FakeApple:
    def __init__(s):
        s.calls, s.bundles, s.caps, s.certs, s.forbid, s.limit = [], {}, [], {}, False, 3
        s.settings, s.refuse = {}, set()  # capabilityType: the settings it was turned on with; capabilities Apple refuses
    def add_cert(s, crt_, name):
        cid = f"C{len(s.certs) + len(s.calls)}"
        s.certs[cid] = {"type": "certificates", "id": cid, "attributes": {
            "name": name, "displayName": name, "certificateType": "DISTRIBUTION", "serialNumber": f"{crt_.serial_number:X}",
            "expirationDate": crt_.not_valid_after_utc.isoformat(), "certificateContent": base64.b64encode(crt_.public_bytes(S.Encoding.DER)).decode()}}
        return cid
    def __call__(s, method, path, **kw):
        s.calls.append((method, path, kw))
        if (method, path) == ("GET", "/bundleIds"):
            return {"data": [b for b in s.bundles.values() if b["attributes"]["identifier"].startswith(kw["params"]["filter[identifier]"])]}
        if (method, path) == ("POST", "/bundleIds"):
            b = dict(kw["json"]["data"], id=f"B{len(s.bundles)}"); s.bundles[b["id"]] = b; return {"data": b}
        if (method, path) == ("POST", "/bundleIdCapabilities"):
            d = kw["json"]["data"]; cap = d["attributes"]["capabilityType"]
            if cap in s.refuse:
                raise RuntimeError(f'App Store Connect POST /bundleIdCapabilities: 409 {{"errors":[{{"detail":"no {cap}"}}]}}')
            s.caps.append((d["relationships"]["bundleId"]["data"]["id"], cap)); s.settings[cap] = d["attributes"].get("settings"); return {"data": d}
        if method == "GET" and path.endswith("/bundleIdCapabilities"):
            if kw.get("params"):  # Apple answers a limit here with a 400
                raise RuntimeError(f"App Store Connect GET {path}: 400 PARAMETER_ERROR.INVALID limit")
            return {"data": [{"attributes": {"capabilityType": c}} for b, c in s.caps if b == path.split("/")[2]]}
        if (method, path) == ("GET", "/certificates"):
            return {"data": list(s.certs.values())}
        if (method, path) == ("POST", "/certificates"):
            if s.forbid:
                raise RuntimeError('App Store Connect POST /certificates: 403 {"errors":[{"code":"FORBIDDEN_ERROR"}]}')
            if len(s.certs) >= s.limit:
                raise RuntimeError('App Store Connect POST /certificates: 409 {"errors":[{"code":"ENTITY_ERROR"}]}')
            attrs = kw["json"]["data"]["attributes"]
            assert attrs["certificateType"] == "DISTRIBUTION" and attrs["csrContent"].startswith("-----BEGIN CERTIFICATE REQUEST")
            csr = X.load_pem_x509_csr(attrs["csrContent"].encode())
            nm, now = X.Name([X.NameAttribute(X.oid.NameOID.COMMON_NAME, "Apple Distribution: Sam Test (TEAM123456)")]), datetime.datetime.now(datetime.timezone.utc)
            made = X.CertificateBuilder().subject_name(nm).issuer_name(nm).public_key(csr.public_key()).serial_number(X.random_serial_number()) \
                .not_valid_before(now - datetime.timedelta(hours=1)).not_valid_after(now + datetime.timedelta(days=365)).sign(k, H.SHA256())
            return {"data": s.certs[s.add_cert(made, "Sam Test")]}
        if method == "DELETE" and path.startswith("/certificates/"):
            del s.certs[path.rsplit("/", 1)[1]]; return {}
        return {"data": []}
import base64
G = boot(tmp / "apikey")
G.asc = apple = FakeApple()
g = G.app.test_client()
assert g.post("/login", data={"password": "sidedrop"}).location == "/setup"
html = g.get("/setup").data.decode()
assert "Choose API Key" in html and "Manual setup" in html and "openssl req -new" in html and "Choose Signing Files" in html
key_only = lambda **f: g.post("/setup", data=dict({"password": "friends-pass", "admin_password": "admin-pass-x", "bundle_id": "com.me.sideload",
    "asc_issuer_id": "69a6de7e-1111-47e3-e053-5b8c7c11a4d1"}, **f, files=[(io.BytesIO(p8), "AuthKey_KEYID12345.p8")]), content_type="multipart/form-data")
apple.forbid = True  # an App Manager key: Apple refuses the certificate, and the error says which role it needs
r = key_only()
assert b"Admin role" in r.data and not (tmp / "apikey" / "cert.p12").exists() and G.needs_setup()
assert [b["attributes"] for b in apple.bundles.values()] == [{"identifier": "com.me.sideload", "name": "SideDrop", "platform": "IOS"}]
ALL_CAPS = ["PUSH_NOTIFICATIONS", "APP_GROUPS", "ASSOCIATED_DOMAINS", "ICLOUD", "GAME_CENTER", "HEALTHKIT", "HOMEKIT", "SIRIKIT",
            "NETWORK_EXTENSIONS", "PERSONAL_VPN", "MULTIPATH", "HOT_SPOT", "NFC_TAG_READING", "CLASSKIT", "AUTOFILL_CREDENTIAL_PROVIDER",
            "ACCESS_WIFI_INFORMATION", "COREMEDIA_HLS_LOW_LATENCY", "APPLE_ID_AUTH", "WALLET", "IN_APP_PURCHASE", "INTER_APP_AUDIO",
            "WIRELESS_ACCESSORY_CONFIGURATION", "DATA_PROTECTION", "MAPS", "APPLE_PAY"]  # the 25 Apple's API took on a real team
assert apple.caps == [("B0", c) for c in ALL_CAPS], apple.caps
assert apple.settings["ICLOUD"] == [{"key": "ICLOUD_VERSION", "options": [{"key": "XCODE_6", "enabled": True}]}]
assert apple.settings["APPLE_ID_AUTH"] == [{"key": "APPLE_ID_AUTH_APP_CONSENT", "options": [{"key": "PRIMARY_APP_CONSENT", "enabled": True}]}]
assert apple.settings["DATA_PROTECTION"] == [{"key": "DATA_PROTECTION_PERMISSION_LEVEL", "options": [{"key": "COMPLETE_PROTECTION", "enabled": True}]}]
assert apple.settings["PUSH_NOTIFICATIONS"] is None
apple.forbid = False
r = key_only()
assert r.location == "/" and not G.needs_setup(), re.findall(rb"class=err>[^<]*", r.data)
made_p12 = (tmp / "apikey" / "cert.p12").read_bytes()
assert G.cert_problems(made_p12, G.P12_PASSWORD) == [] and len(G.P12_PASSWORD) >= 20  # signs: our key, Apple's Distribution cert
assert G.load_json(G.SETUP)["p12_password"] == G.P12_PASSWORD and os.environ["ASC_KEY_ID"] == "KEYID12345"
assert len(apple.bundles) == 1 and len(apple.caps) == 25 and len(apple.certs) == 1  # the App ID made once, not again on the retry
assert [m for m, p, _ in apple.calls].count("DELETE") == 0
assert G.ensure_app_id("com.me.*") and len(apple.caps) == 25 and not G.ensure_app_id("com.me.*")  # a wildcard gets no capabilities
# an App ID that already exists (made by hand, with Push and App Groups) gets the ones it lacks; one Apple refuses is skipped
apple.bundles["BX"] = {"type": "bundleIds", "id": "BX", "attributes": {"identifier": "com.me.hand"}}
apple.caps += [("BX", "PUSH_NOTIFICATIONS"), ("BX", "APP_GROUPS")]
apple.refuse = {"HEALTHKIT"}
assert G.ensure_app_id("com.me.hand") and [c for b, c in apple.caps if b == "BX"] == ["PUSH_NOTIFICATIONS", "APP_GROUPS"] + [
    c for c in ALL_CAPS if c not in ("PUSH_NOTIFICATIONS", "APP_GROUPS", "HEALTHKIT")]
n = len(apple.caps); apple.refuse = set()
assert G.ensure_app_id("com.me.hand") and apple.caps[n:] == [("BX", "HEALTHKIT")]  # tried again next time
assert not G.ensure_app_id("com.me.hand") and len(apple.caps) == n + 1  # nothing missing: the profile needn't change
apple.bundles["BY"] = {"type": "bundleIds", "id": "BY", "attributes": {"identifier": "com.me.nopush"}}
apple.refuse = {"PUSH_NOTIFICATIONS"}
try:
    G.ensure_app_id("com.me.nopush"); raise AssertionError("Push refused, yet no error")
except RuntimeError as e:
    assert "PUSH_NOTIFICATIONS" in str(e)
apple.refuse = set(); del apple.bundles["BX"], apple.bundles["BY"]
# at start: a profile made for another certificate or App ID, or an App ID that just got capabilities, is made again and every
# app signed again; a profile that fits is left alone
regens, resign_all0, gprof0 = [], G.resign_all, G.PROFILE.read_bytes() if G.PROFILE.exists() else None
G.resign_all = lambda: regens.append(1)
_, gcert, _ = P12x.load_key_and_certificates(made_p12, G.P12_PASSWORD.encode())
gprof = lambda der, appid: G.PROFILE.write_bytes(b"\x30junk" + plistlib.dumps({"DeveloperCertificates": [der], "Entitlements": {
    "application-identifier": appid, "com.apple.developer.team-identifier": "TEAM"}}) + b"\x00")
gprof(gcert.public_bytes(S.Encoding.DER), "TEAM.com.me.sideload")
assert G.BUNDLE_ID == "com.me.sideload" and G.profile_stale() is None
G.heal_signing(); assert regens == []
gprof(dcrt.public_bytes(S.Encoding.DER), "TEAM.com.me.sideload")
assert "another certificate" in G.profile_stale(); G.heal_signing(); assert regens == [1]
gprof(gcert.public_bytes(S.Encoding.DER), "TEAM.com.me.*")
assert "com.me.*" in G.profile_stale(); G.heal_signing(); assert regens == [1, 1]
gprof(gcert.public_bytes(S.Encoding.DER), "TEAM.com.me.sideload")
apple.caps.remove(("B0", "MAPS"))  # a capability added to the list since the profile was made
G.heal_signing(); assert regens == [1, 1, 1] and ("B0", "MAPS") in apple.caps
G.heal_signing(); assert regens == [1, 1, 1]
G.PROFILE.unlink(); G.heal_signing(); assert regens == [1, 1, 1]  # no profile yet: the first registration makes it
G.resign_all = resign_all0
if gprof0 is not None: G.PROFILE.write_bytes(gprof0)
# Manage: Make New Certificate with the account full lists the certificates and revokes nothing; the pick is revoked, then a new one made
apple.add_cert(dist_cert("Apple Distribution: Old Mac (TEAM123456)"), "Old Mac"); apple.add_cert(dist_cert(days=40), "Elsewhere")
ga = G.app.test_client(); assert ga.get("/?password=admin-pass-x").location == "/"
html = ga.get("/admin/signing").data.decode(); csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
assert "Make New Certificate" in html and "Choose API Key" in html and "Upload cert.p12 Instead" in html and "AuthKey_KEYID12345.p8" in html
assert re.search(r"Role</div><span class=val>Admin<", html), "the key made a certificate at setup: Admin"
r = ga.post("/admin/signing", data={"csrf": csrf, "make": "1"}).data.decode()
assert "as many Apple Distribution certificates" in r and "stop opening" in r and r.count('name=revoke value=') == 3
assert "Old Mac" in r and "Elsewhere" in r and r.count("SideDrop's certificate") == 1 and "expires" in r and "made " in r
assert [m for m, p, _ in apple.calls].count("DELETE") == 0 and (tmp / "apikey" / "cert.p12").read_bytes() == made_p12
assert "isn&#39;t in your account" in ga.post("/admin/signing", data={"csrf": csrf, "make": "1", "revoke": "nope"}).data.decode()
old = next(i for i, c in apple.certs.items() if c["attributes"]["name"] == "Old Mac")
r = ga.post("/admin/signing", data={"csrf": csrf, "make": "1", "revoke": old})
assert r.location == "/admin/signing?done=signing" and [p for m, p, _ in apple.calls if m == "DELETE"] == [f"/certificates/{old}"]
assert old not in apple.certs and len(apple.certs) == 3 and (tmp / "apikey" / "cert.p12").read_bytes() != made_p12
assert G.cert_problems((tmp / "apikey" / "cert.p12").read_bytes(), G.P12_PASSWORD) == [] and len(apple.bundles) == 2  # App ID kept
# the manual path still takes an uploaded cert.p12 on Manage, and asks Apple for nothing
before = len(apple.calls)
r = ga.post("/admin/signing", data={"csrf": csrf, "p12_password": "p12-secret", "files": [(io.BytesIO(p12), "cert.p12")]}, content_type="multipart/form-data")
assert r.location == "/admin/signing?done=signing" and (tmp / "apikey" / "cert.p12").read_bytes() == p12 and G.P12_PASSWORD == "p12-secret"
assert all(m == "GET" for m, _, _ in apple.calls[before:])
assert ga.post("/admin/signing", data={"csrf": csrf, "bundle_id": "com.me.other"}).location == "/admin/signing?done=signing"  # a new App ID is made
assert [b["attributes"]["identifier"] for b in apple.bundles.values()] == ["com.me.sideload", "com.me.*", "com.me.other"]

# F12: Manage changes a password .env sets: an override in setup.json that signs out the old password's sessions (not the admin
# making it), that .env wins over again once .env holds a different value, and that 'Use .env Password' drops
envd = tmp / "f12"; envd.mkdir()
ENV12 = dict(PASSWORD="env-friends-pass", ADMIN_PASSWORD="env-admin-pass", SECRET_KEY="f" * 32)
J = boot(envd, **ENV12)
friend, boss, other = J.app.test_client(), J.app.test_client(), J.app.test_client()
assert friend.post("/login", data={"password": "env-friends-pass"}).location == "/" and b"Register iPhone" in friend.get("/").data
assert boss.get("/?password=env-admin-pass").location == "/" and other.get("/?password=env-admin-pass").location == "/"
html = boss.get("/admin/passwords").data.decode(); csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
assert html.count("Set in .env") == 2 and "name=password " in html and "name=admin_password " in html and "data-env=1" in html
assert "Change the Password?" in html and "This replaces the password from .env" in html and "Use .env Password" not in html
assert "Sign Out Everyone" in html and "Keep Signed In" in html and "window.confirm" not in html and "activeElement.blur()" in html  # keyboard down first
p12post = lambda cl, **f: cl.post("/admin/passwords", data=dict(f, csrf=csrf))
assert b"Confirm replacing" in p12post(boss, password="new-friends-pass").data and J.password_ok("env-friends-pass")  # no confirm: nothing changes
assert b"different ones" in p12post(boss, password="env-admin-pass", replace_env="1").data
assert p12post(boss, password="new-friends-pass", replace_env="1", signout="1").location == "/admin/passwords?done=passwords"
saved = (envd / "setup.json").read_text()
assert "new-friends-pass" not in saved and "env-friends-pass" not in saved and "password_override" in saved
assert "err=1" in J.app.test_client().post("/login", data={"password": "env-friends-pass"}).location  # old one refused
assert "err=1" in J.app.test_client().get("/?password=env-friends-pass").location  # and old links
assert J.app.test_client().post("/login", data={"password": "new-friends-pass"}).location == "/"  # new one works
assert b"Register iPhone" not in friend.get("/").data and friend.post("/check").status_code == 403  # the friend signed in with the old one is out
assert b"Changed here, over the one in .env" in boss.get("/admin/passwords").data  # the admin stays in
html = boss.get("/admin/passwords").data.decode()
assert html.count("Use .env Password") == 1 and "Use the .env Password?" in html
# the admin password too: other admin iPhones are signed out, the one making the change stays
assert p12post(boss, admin_password="new-admin-pass", replace_env="1", signout="1").location == "/admin/passwords?done=passwords"
assert boss.get("/admin/passwords").status_code == 200 and other.get("/admin/passwords").location == "/"
assert J.password_ok("new-admin-pass", admin=True) and not J.password_ok("env-admin-pass", admin=True)
# a restart with the same .env keeps the overrides
J2 = boot(envd, **ENV12)
assert J2.password_ok("new-friends-pass") and not J2.password_ok("env-friends-pass") and J2.password_ok("new-admin-pass", admin=True)
# 'Use .env Password' drops the friends' override: .env's works again, sessions made with the override are signed out
friend = J2.app.test_client(); boss = J2.app.test_client()
assert friend.post("/login", data={"password": "new-friends-pass"}).location == "/" and boss.get("/?password=new-admin-pass").location == "/"
html = boss.get("/admin/passwords").data.decode(); csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
assert boss.post("/admin/passwords", data={"csrf": csrf, "use_env": "PASSWORD", "signout": "1"}).location == "/admin/passwords?done=env"
assert J2.password_ok("env-friends-pass") and not J2.password_ok("new-friends-pass") and J2.password_ok("new-admin-pass", admin=True)
assert b"Register iPhone" not in friend.get("/").data and b"works again" in boss.get("/admin/passwords?done=env").data
# .env edited to a different admin password: .env wins and the override is dropped
J3 = boot(envd, PASSWORD="env-friends-pass", ADMIN_PASSWORD="edited-admin-pass", SECRET_KEY="f" * 32)
assert J3.password_ok("edited-admin-pass", admin=True) and not J3.password_ok("new-admin-pass", admin=True)
assert "password_override" not in (envd / "setup.json").read_text() and J3.password_ok("env-friends-pass")
# Keep Signed In: the password changes, but iPhones signed in with the old one stay signed in (as before F12)
friend, boss = J3.app.test_client(), J3.app.test_client()
assert friend.post("/login", data={"password": "env-friends-pass"}).location == "/" and boss.get("/?password=edited-admin-pass").location == "/"
html = boss.get("/admin/passwords").data.decode(); csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
assert boss.post("/admin/passwords", data={"csrf": csrf, "password": "kept-friends-pass", "replace_env": "1", "signout": "0"}).location == "/admin/passwords?done=passwords"
assert J3.password_ok("kept-friends-pass") and not J3.password_ok("env-friends-pass")
assert b"Register iPhone" in friend.get("/").data, "Keep Signed In kept the friend signed in"
assert "err=1" in J3.app.test_client().post("/login", data={"password": "env-friends-pass"}).location  # but the old one no longer signs in
# the iPhones page loads in the bottom reload bar, not a row that pushes the list down
html = boss.get("/admin/iphones").data.decode()
assert 'getElementById("rbarT")' in html and 'class="row load"' not in html
# an upload the server can't write shows an error on the page, not a 500
fd = envd / "files"; fd.mkdir(exist_ok=True); fd.chmod(0o500)
r = boss.post("/admin/files", data={"csrf": csrf, "files": [(io.BytesIO(b"x"), "a.txt")]}, content_type="multipart/form-data")
rj = boss.post("/admin/files", data={"csrf": csrf, "json": "1", "files": [(io.BytesIO(b"x"), "a.txt")]}, content_type="multipart/form-data")
fd.chmod(0o700)
assert r.status_code == 200 and b"can&#39;t write to the data folder" in r.data, r.status_code
assert rj.status_code == 500 and "can't write to the data folder" in rj.json["error"], rj.data  # F13: the upload row shows it, with Retry
# the manual certificate steps are on the page, not a link out
html = boss.get("/admin/signing").data.decode()
assert "openssl pkcs12 -export" in html and "Apple Distribution" in html and "docs/developer-account.md" not in html

# F16 invite links: 'Anyone with the link' signs in like the friends' password; 'One iPhone' invites register exactly one iPhone
idir = tmp / "invites"; (idir / "apps").mkdir(parents=True)
I = boot(idir, PASSWORD="friends-pass-16", ADMIN_PASSWORD="admin-pass-16", SECRET_KEY="i" * 32)
iudids = []
I.asc = lambda m, path, **kw: (m == "POST" and iudids.append(kw["json"]["data"]["attributes"]["udid"]), {"data": []})[1]
I.regen_profile = lambda: I.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": iudids}))
boss = I.app.test_client(); assert boss.get("/?password=admin-pass-16").location == "/"
assert "href=/admin/invites" in boss.get("/admin").data.decode()
html = boss.get("/admin/invites").data.decode(); csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
assert "friends-pass-16" not in html and "Copy Link" in html and "navigator.clipboard.writeText" in html and "navigator.share" in html
# B11: an unused row's COPY, SHARE and REVOKE wrap onto their own line in equal parts (squished beside the name at 320-375px)
assert ".irow[data-link]{flex-wrap:wrap" in html and ".irow[data-link] .lbtn{display:contents}" in html and "form{flex:1 1 40px" in html
join_link = lambda: re.search(r'data-link="https://x.test(/join/[0-9a-f]{32})"', boss.get("/admin/invites").data.decode()).group(1)
inv = lambda **f: boss.post("/admin/invites", data=dict(f, csrf=csrf))
signed_in = lambda cl: (lambda r: r.status_code == 200 and b"action=/login" not in r.data)(cl.get("/"))
# the anyone link signs in as a friend; a made-up one refuses
anyone, j = I.app.test_client(), join_link()
assert anyone.get(j).location == "/?go=setup" and b"Register iPhone" in anyone.get("/").data
assert I.app.test_client().get("/join/" + "0" * 32).status_code == 403 and I.app.test_client().get("/join/x").status_code == 403
# B43: a browser that blocks cookies (Safari's Block All Cookies) follows the link's redirect signed out: it says why, no password form
nc = I.app.test_client(use_cookies=False); r = nc.get(j); h = nc.get(r.location).data.decode()
assert r.location == "/?go=setup" and "Block All Cookies" in h and "type=password" not in h, h[-600:]
assert "Settings &gt; Apps &gt; Safari &gt; Advanced" in h or "Settings > Apps > Safari > Advanced" in h, h[-600:]  # B46: iOS 27 keeps it under Advanced
assert "type=password" in I.app.test_client().get("/").data.decode()  # plain / signed out still has the password form
# Make New Link: the old link stops, sessions made with it stay; the new one works
assert inv(do="rotate").location == "/admin/invites?done=newlink"
# B27: the page's fetch (X-Copy) gets the new link as JSON to copy in the tap; the page carries the handler
cp = boss.post("/admin/invites", data=dict(do="rotate", csrf=csrf), headers={"X-Copy": "1"}).get_json()
assert cp["link"] == "https://x.test" + join_link() and cp["next"] == "/admin/invites?done=newlinkc"
cp = boss.post("/admin/invites", data=dict(do="new", name="Cy", csrf=csrf), headers={"X-Copy": "1"}).get_json()
assert cp["link"].startswith("https://x.test/invite/") and cp["next"].endswith("&copied=1") and "(copied)" in boss.get(cp["next"]).data.decode()
assert boss.get("/admin/invites").data.decode().count("<form class=\"c mg\" data-copy") == 2 and "new ClipboardItem" in boss.get("/admin/invites").data.decode()
assert I.app.test_client().get(j).status_code == 403 and signed_in(anyone)
j = join_link(); assert I.app.test_client().get(j).location == "/?go=setup"
# changing the friends' password with Sign Out Everyone kills the link too
assert boss.post("/admin/passwords", data={"csrf": csrf, "password": "friends-pass-17", "replace_env": "1", "signout": "1"}).location == "/admin/passwords?done=passwords"
assert I.app.test_client().get(j).status_code == 403 and not signed_in(anyone)
assert I.app.test_client().get(join_link()).location == "/?go=setup"
# a one-iPhone invite: the guest it signs in can register; Manage is 403 to them
tok = re.search(r"new=([\w-]+)$", inv(do="new", name="Sam <x>").location).group(1)
html = boss.get(f"/admin/invites?new={tok}").data.decode()
assert f'data-link="https://x.test/invite/{tok}"' in html and "New link for Sam x" in html and "Not used" in html
guest, early = I.app.test_client(), I.app.test_client()
assert guest.get(f"/invite/{tok}").location == "/?go=setup" and b"Register iPhone" in guest.get("/").data
assert b'placeholder="Your name"' not in guest.get("/").data  # a named invite skips the name step
# F31: the link is a guest's access: no password field anywhere on their pages, and no Sign Out (nothing to sign back in with)
gh = guest.get("/").data
assert b"type=password" not in gh and b"action=/login" not in gh and b"href=/logout>Sign Out" not in gh
# B20: a guest gets Settings' Admin Login row too (B19 hid it), pushing /admin's password prompt
assert b'<a class="row mrow" href=/admin data-push id=adminRow>' in gh and b"<div>Admin Login</div>" in gh
fr = I.app.test_client(); fr.get(join_link()); assert b"href=/logout>Sign Out" in fr.get("/").data  # friends keep Sign Out
assert b"href=/logout>Sign Out" in boss.get("/").data
gp = enroll(guest, name="Someone Else")
assert b"/udid/Sam%20x/g/" in gp and b"Someone" not in gp, "registered under the invite's name, not the form's"
assert early.get(f"/invite/{tok}").location == "/?go=setup" and signed_in(early)  # someone else opening the shared link before it's used
for p in ("/admin/invites", "/admin/passwords", "/admin/iphones", "/admin/devices.json", "/admin/files"):
    assert guest.get(p).status_code == 403, p
assert guest.post("/admin/invites", data={"do": "new"}).status_code == 403
# B20: /admin itself is the password prompt for a guest (not 403); a right admin password there makes that browser admin, as a normal
# login does (another guest of the same invite, so `guest` stays a guest for the tests below)
gr = guest.get("/admin"); assert gr.status_code == 200 and b"Admin password" in gr.data and b"href=/admin/invites" not in gr.data
g2 = I.app.test_client(); assert g2.get(f"/invite/{tok}").location == "/?go=setup"
assert g2.post("/admin", data={"password": "admin-pass-16"}).location == "/admin"
assert "href=/admin/invites" in g2.get("/admin").data.decode() and g2.get("/admin/invites").status_code == 200
g2s = g2.get("/").data.decode(); assert "Admin Settings" in g2s and "id=adminRow" not in g2s and "href=/logout>Sign Out" in g2s
assert boss.get(f"/invite/{tok}").location == "/?go=setup" and boss.get("/admin/invites").status_code == 200  # the admin trying it stays admin
# the first UDID through it uses it up; a second UDID is refused, the same one again is fine
iurl = plistlib.loads(enroll(guest, name=""))["PayloadContent"]["URL"]
assert "/udid/Sam%20x/g/" + tok + "/" in iurl, iurl
ipost = lambda udid: I.app.test_client().post(path_qs(iurl), data=b"\x30\x80" + plistlib.dumps({"UDID": udid, "PRODUCT": "iPhone14,2"}) + b"\x00")
# B12: Invite Friends' refresh (/admin/invites.json, polled by the open page and run by Reload) follows the invite being used
assert guest.get("/admin/invites.json").status_code == 403 and I.app.test_client().get("/admin/invites.json").status_code == 403
rj0 = boss.get("/admin/invites.json").get_json(); page0 = boss.get("/admin/invites").data.decode()
assert rj0["states"][tok] == "unused" and "Not used" in rj0["html"] and f'data-link="https://x.test/invite/{tok}"' in rj0["html"]
assert f'<div data-invites data-sig="{rj0["sig"]}">' in page0 and rj0["html"] in page0  # the page draws the same rows it refreshes with
assert boss.get("/admin/invites.json").get_json()["sig"] == rj0["sig"]  # nothing changed: same signature, so the open page leaves its rows
r = ipost("GUEST-1"); assert r.status_code == 301 and r.location.endswith("/?enrolled=" + I.device_token("GUEST-1")) and iudids == ["GUEST-1"]
gloc = path_qs(r.location)
for who in (guest, I.app.test_client()):  # B27: Safari after the profile install, with the invite's session or none
    gr = who.get(gloc); assert gr.status_code == 200, gr.status_code
    gh = gr.data.decode(); assert "Registered" in gh and "placeholder=\"Your name\"" not in gh and "id=reg" not in gh, gh[:300]
    assert gr.headers["Cache-Control"] == "no-store" and r.headers["Cache-Control"] == "no-store"  # the 301 too
    assert who.get("/?_=1").headers["Cache-Control"] == "no-store"
bg_idle(I)
rj1 = boss.get("/admin/invites.json").get_json()
assert rj1["states"][tok] == "used" and rj1["sig"] != rj0["sig"] and "Used by Sam x iPhone14,2 on" in rj1["html"]
assert f'data-link="https://x.test/invite/{tok}"' not in rj1["html"] and "REVOKE" in rj1["html"]  # no COPY for a used link; still revocable
r = ipost("GUEST-2"); assert r.status_code == 301 and r.location == f"https://x.test/invite/{tok}" and iudids == ["GUEST-1"]
try:
    I.register("GUEST-3", "x", invite=(tok, "")); raise AssertionError("second UDID registered")
except I.InviteRefused as e:
    assert str(e) == I.INVITE_USED == "This invite already registered an iPhone. Ask for a new one."
assert ipost("GUEST-1").status_code == 301 and I.profile_udids() == {"GUEST-1"}
assert "Used by Sam x iPhone14,2 on" in boss.get("/admin/invites").data.decode()
# F56: a used row has RENAME (do=rename), same name rules as do=new; refused for a bad CSRF token, an unknown or an unused invite
ip = boss.get("/admin/invites").data.decode()
assert ip.count("value=rename>") == 1 and f'value=rename><input type=hidden name=tok value="{tok}"><input type=hidden name=name value="Sam x"><button class=act>RENAME</button>' in ip
assert boss.post("/admin/invites", data=dict(do="rename", tok=tok, name="Nope", csrf="wrong")).status_code == 403
assert guest.post("/admin/invites", data=dict(do="rename", tok=tok, name="Nope", csrf=csrf)).status_code == 403
utok2 = re.search(r"new=([\w-]+)$", inv(do="new", name="Un").location).group(1)
assert inv(do="rename", tok=utok2, name="Nope").status_code == 400 and inv(do="rename", tok="nope", name="Nope").status_code == 400
inv(do="revoke", tok=utok2)
assert I.load_invites()[tok]["name"] == "Sam x"
assert inv(do="rename", tok=tok, name="  Sammy <b>Lee</b>! " + "z" * 40).location == "/admin/invites?done=renamed"
assert I.load_invites()[tok]["name"] == ("Sammy bLeeb " + "z" * 40)[:30] and "Renamed." in boss.get("/admin/invites?done=renamed").data.decode()
assert boss.get("/admin/invites.json").get_json()["sig"] != rj1["sig"] and "Sammy bLeeb" in boss.get("/admin/invites.json").get_json()["html"]
assert inv(do="rename", tok=tok, name="Sam x").status_code == 302 and I.load_invites()[tok]["name"] == "Sam x"
# after use: the session that registered stays in (the Home Screen app copies its cookies), other sessions are out, the link
# opens again only with that iPhone's device cookie
assert signed_in(guest) and not signed_in(early)
r = I.app.test_client().get(f"/invite/{tok}"); assert r.status_code == 403 and I.INVITE_USED.encode() in r.data
hs = I.app.test_client(); hs.set_cookie("device", I.device_token("GUEST-1"))
assert hs.get(f"/invite/{tok}").location == "/?go=setup" and signed_in(hs)
other = I.app.test_client(); other.set_cookie("device", I.device_token("GUEST-2"))
assert other.get(f"/invite/{tok}").status_code == 403
# F31: the registered iPhone with no session (a Home Screen app that lost it) is signed back in by its device cookie, no password;
# a stale guest session (someone else's, after the link was used) is told why, not shown a password form
lost = I.app.test_client(); lost.set_cookie("device", I.device_token("GUEST-1"))
assert lost.get("/").location == "/" and signed_in(lost) and b"type=password" not in lost.get("/").data
r = early.get("/"); assert r.status_code == 403 and I.INVITE_USED.encode() in r.data and b"type=password" not in r.data and b"href=/logout" in r.data
assert b"action=/login" in early.get("/logout", follow_redirects=True).data  # its way to the password form, if it has one
assert not signed_in(other) and b"action=/login" in other.get("/").data  # an iPhone no invite registered: the password form as before
assert b"open it again: it signs you in with no password" in other.get("/").data
# B8: Reload for an invite guest. The session that registered (no device cookie) and the iPhone's device cookie both get past
# /refresh (not 403; this setup's fake profile can't re-sign, a 500 refreshIn still follows) and a "/" with what refreshIn swaps in
for cl in (guest, hs, lost):
    assert cl.post("/refresh").status_code != 403
    h = cl.get("/").data.decode(); assert all(f"id={i}" in h for i in ("t-apps", "t-ifizbox", "stamp")), h[:300]
# a stale guest session: /refresh 403 and "/" a page without the lists, so the page reloads to that page (the invite's "used" message)
stale = I.app.test_client()
with stale.session_transaction() as s:
    s.update(ok=True, pv=["g", tok, "not-the-registering-session"])
assert stale.post("/refresh").status_code == 403 and stale.get("/").status_code == 403 and b"id=t-apps" not in stale.get("/").data
# and the page's side: a refused /refresh reloads the page, an unreachable server says so in the bar, a page refreshIn can't swap in
# reloads the page, a fresh "/" (no cached copy), and a hung request can't leave Reload dead
h = guest.get("/").data.decode()
assert '.then(r=>r.status==403?bust():refreshIn(1),()=>refreshIn(1))' in h and "setTimeout(()=>ac&&ac.abort(),120000)" in h
assert 'fetch("/",{credentials:"same-origin",cache:"no-store"}).then(r=>{if(!r.ok)throw"page";return r.text()},()=>{throw"net"})' in h
assert '.catch(e=>{if(!loud)return;if(e=="net")return reloadFail().then(bust);bust()})' in h and "function bust()" in h and 'searchParams.set("_",n)' in h in h and 'rbarT.textContent="Couldn\'t Reach SideDrop"' in h
assert "#rbar.fail .spin{display:none}" in h and "i.oninput&&i.oninput()" in h
# B7: iOS returns to /?enrolled=<tok> after the profile install, often with no session and no cookie: that signs in the invite's
# guest on that one request (no password form), sets the device cookie, and the next plain load stays in
back = I.app.test_client(); r = back.get("/?enrolled=" + I.device_token("GUEST-1"))
assert r.status_code == 200 and b"type=password" not in r.data and b"action=/login" not in r.data and b"id=t-apps" in r.data, r.data[:300]
assert f"device={I.device_token('GUEST-1')}" in r.headers.get("Set-Cookie", "") and b"id=welcome" in r.data
with back.session_transaction() as s:
    assert s["pv"][:2] == ["g", tok]
assert signed_in(back) and back.get("/").status_code == 200
nope = I.app.test_client(); assert b"action=/login" in nope.get("/?enrolled=" + I.device_token("GUEST-2")).data  # an iPhone no invite registered
assert b"action=/login" in nope.get("/?enrolled=GUEST-1.forged").data and not signed_in(nope)
# a fresh cookie jar (Home Screen app) opening the used invite is told to install the profile again, which re-identifies the
# iPhone: that profile's GUEST-1 post lands on ?enrolled= (signed in as above), another iPhone's is refused
r = I.app.test_client().get(f"/invite/{tok}"); assert b"Install Profile" in r.data and f'action="/invite/{tok}/profile"'.encode() in r.data and b"type=password" not in r.data
pr = I.app.test_client().get(f"/invite/{tok}/profile"); assert pr.status_code == 303 and "/enroll/profile/Sam%20x/g/" + tok + "/" in pr.location
again = plistlib.loads(I.app.test_client().get(path_qs(pr.location)).data)["PayloadContent"]["URL"]
apost = lambda udid: I.app.test_client().post(path_qs(again), data=plistlib.dumps({"UDID": udid, "PRODUCT": "iPhone14,2"}))
assert apost("GUEST-1").location.endswith("/?enrolled=" + I.device_token("GUEST-1")) and apost("GUEST-2").location == f"https://x.test/invite/{tok}"
assert iudids == ["GUEST-1"] and I.app.test_client().get("/invite/nope/profile").location == "/invite/nope"
# expired: refused, sessions from it out, its profile can't register
etok = re.search(r"new=([\w-]+)$", inv(do="new").location).group(1)
eg = I.app.test_client(); assert eg.get(f"/invite/{etok}").location == "/?go=setup"
eurl = plistlib.loads(enroll(eg))["PayloadContent"]["URL"]
invs = I.load_invites(); invs[etok]["exp"] = time.time() - 1; I.save_json(I.INVITES, invs)
assert not signed_in(eg) and b"expired" in I.app.test_client().get(f"/invite/{etok}").data and I.app.test_client().get(f"/invite/{etok}").status_code == 403
assert I.app.test_client().post(path_qs(eurl), data=plistlib.dumps({"UDID": "GUEST-E"})).location == f"https://x.test/invite/{etok}" and "GUEST-E" not in iudids
# F56: the page drops an expired, unused link from the list (and from invites.json); its link still says it expired, not revoked
assert etok not in boss.get("/admin/invites").data.decode() and etok not in I.load_invites()
assert "Expired" not in boss.get("/admin/invites").data.decode() and etok not in boss.get("/admin/invites.json").get_json()["states"]
er = I.app.test_client().get(f"/invite/{etok}"); assert er.status_code == 403 and I.INVITE_EXPIRED in er.data.decode() and "turned it off" not in er.data.decode()
assert I.load_json(I.INVITES_REVOKED)[I.invite_hash(etok)]["expired"] and etok not in (idir / "invites-revoked.json").read_text()
xtok = re.search(r"new=([\w-]+)$", inv(do="new").location).group(1)  # making a new link drops expired ones too
invs = I.load_invites(); invs[xtok]["exp"] = time.time() - 1; I.save_json(I.INVITES, invs)
ytok = re.search(r"new=([\w-]+)$", inv(do="new", name="Yo").location).group(1)
assert xtok not in I.load_invites() and ytok in I.load_invites() and I.INVITE_EXPIRED.encode() in I.app.test_client().get(f"/invite/{xtok}").data
inv(do="revoke", tok=ytok)
# revoked: refused and its guest signed out; revoking the used one leaves its iPhone registered
rtok = re.search(r"new=([\w-]+)$", inv(do="new", name="Kim").location).group(1)
rg = I.app.test_client(); assert rg.get(f"/invite/{rtok}").location == "/?go=setup"
assert inv(do="revoke", tok=rtok).location == "/admin/invites?done=revoked"
assert not signed_in(rg) and I.app.test_client().get(f"/invite/{rtok}").status_code == 403 and "Kim" not in boss.get("/admin/invites").data.decode()
# B15: a revoked link says it was turned off (and to open a newer link), an unknown one says SideDrop doesn't know it; the revoked
# note holds a hash, never the token
r = I.app.test_client().get(f"/invite/{rtok}").data.decode()
assert "The person who sent this link for Kim turned it off" in r and "newer link" in r and "doesn&#39;t know" not in r, r[-600:]
assert rtok not in (idir / "invites-revoked.json").read_text() and I.invite_hash(rtok) in I.load_json(I.INVITES_REVOKED)
r = I.app.test_client().get("/invite/ULHMz-not-a-real-link"); assert r.status_code == 403
assert "doesn&#39;t know this invite link" in r.data.decode() and "turned it off" not in r.data.decode()
assert "turned it off" in rg.get("/").data.decode()  # the revoked link's own session is told the same
h = boss.get("/admin/invites").data.decode()
assert 'document.addEventListener("copy",h,true)' in h and "if(c&&got)return ok();" in h and '"NOT COPIED":"Not Copied"' in h
inv(do="revoke", tok=tok)
assert not signed_in(guest) and not signed_in(hs) and I.profile_udids() == {"GUEST-1"}
gone = I.app.test_client(); gone.set_cookie("device", I.device_token("GUEST-1"))
assert not signed_in(gone)  # F31: a revoked invite's device cookie signs nobody in
# B9: make, revoke, make again. The friend's iPhone (GUEST-1, registered through the revoked link) opens the new one in Safari: the
# iPhone is already registered, so nothing ever used the new link, its Home Screen app (the revoked link's session, the device
# cookie) said "doesn't work any more", and 7 days on Safari's session said "expired". An iPhone already in the profile uses an
# unused invite on opening it, so every cookie jar of that iPhone gets in, past the 7 days, after a restart, and after a crawler
safari, homeapp = I.app.test_client(), I.app.test_client()
for cl in (safari, homeapp):
    cl.set_cookie("device", I.device_token("GUEST-1"))
    with cl.session_transaction() as s:
        s.update(ok=True, pv=["g", tok, "the-revoked-links-session"])
ntok = re.search(r"new=([\w-]+)$", inv(do="new", name="Sam").location).group(1)
assert I.app.test_client().get(f"/invite/{ntok}").location == "/?go=setup"  # a link-preview crawler (no cookies) uses nothing up
assert "Not used" in boss.get("/admin/invites").data.decode()
# B10: a preview crawler (Discord, iMessage's facebookexternalhit, WhatsApp) gets a 200 with the og: card from both kinds of link, valid
# or not (a 403 shows no embed), and is neither signed in nor uses anything up, even when it keeps cookies
for ua in ("Mozilla/5.0 (compatible; Discordbot/2.0; +https://discordapp.com)", "facebookexternalhit/1.1 Facebot Twitterbot/1.0", "WhatsApp/2.23.20.0"):
    for link in (join_link(), f"/invite/{ntok}", f"/invite/{tok}", "/join/" + "0" * 32, "/invite/nope"):
        bot = I.app.test_client()
        r = bot.get(link, headers={"User-Agent": ua})
        assert r.status_code == 200 and "Set-Cookie" not in r.headers, (ua, link, r.status_code)
        h = r.data.decode()
        assert 'property=og:title content="You\'re invited to SideDrop"' in h and 'property=og:image content="https://x.test/static/og.png"' in h
        assert f'property=og:url content="https://x.test{link}"' in h and "type=password" not in h and len(r.data) < 4000
        assert not signed_in(bot)
assert I.app.test_client().get("/static/og.png").status_code == 200  # the card's image needs no session either
assert "Not used" in boss.get("/admin/invites").data.decode()
assert safari.get(f"/invite/{ntok}").location == "/?go=setup" and signed_in(safari)
assert "Used by Sam iPhone14,2 on" in boss.get("/admin/invites").data.decode() and I.profile_udids() == {"GUEST-1"}
assert homeapp.get("/").status_code == 302 and signed_in(homeapp), homeapp.get("/").data[:300]
invs = I.load_invites(); invs[ntok]["exp"] = time.time() - 1; I.save_json(I.INVITES, invs)  # 7 days on
assert signed_in(safari) and signed_in(homeapp)
I2 = boot(idir, PASSWORD="friends-pass-16", ADMIN_PASSWORD="admin-pass-16", SECRET_KEY="i" * 32)  # a restart, or a second worker
later = I2.app.test_client(); later.set_cookie("device", I2.device_token("GUEST-1")); later.get("/")
assert signed_in(later) and I2.app.test_client().get(f"/invite/{ntok}").status_code == 403  # used: other iPhones still refused
# an iPhone not registered yet opening it after the link was made, revoked and made again registers through the new one as before
utok = re.search(r"new=([\w-]+)$", inv(do="new").location).group(1); inv(do="revoke", tok=utok)
vtok = re.search(r"new=([\w-]+)$", inv(do="new").location).group(1)
nu = I.app.test_client(); assert nu.get(f"/invite/{utok}").status_code == 403 and nu.get(f"/invite/{vtok}").location == "/?go=setup" and signed_in(nu)
assert "Not used" in boss.get("/admin/invites").data.decode()
inv(do="revoke", tok=ntok); inv(do="revoke", tok=vtok)
# F30: every setup or invite link, opened in a fresh browser, lands on the setup steps unfolded at step 1 (Stolen Device Protection),
# not on Home with them folded; plain / keeps them folded, a registered iPhone has none, the admin's own ?password= link stays on /
setup_open = lambda h: '<div id=setup>' in h and 'id=setupT aria-expanded=true' in h and h.index('id=sdp open') < h.index('id=reg>')
ftok = re.search(r"new=([\w-]+)$", inv(do="new", name="Lee").location).group(1)
for link in (join_link(), f"/invite/{ftok}", "/?password=friends-pass-17"):
    fresh = I.app.test_client(); r = fresh.get(link, follow_redirects=True)
    assert r.status_code == 200 and r.request.path == "/" and r.request.args.get("go") == "setup" and setup_open(r.data.decode()), link
    assert not setup_open(fresh.get("/").data.decode()) and "<div id=setup hidden>" in fresh.get("/").data.decode(), link
    assert 'history.replaceState(history.state,"","/"+location.hash)' in r.data.decode()  # the page drops ?go=setup from the address bar
assert I.app.test_client().get("/?password=admin-pass-16").location == "/"
# B45: tapping 'I turned it off' folds step 1 and scrolls #scr to step 2 (Register this iPhone) with goTo, not leaving the person near the bottom
sdp_js = re.search(r"function sdpDone\(save\)\{.*?\n.*?\}\}", r.data.decode()).group(0)
assert "goTo(reg)" in sdp_js and "preventScroll:true" in sdp_js, sdp_js
reg1 = I.app.test_client(); reg1.set_cookie("device", I.device_token("GUEST-1")); reg1.get("/?password=friends-pass-17")
h = reg1.get("/?go=setup").data.decode(); assert "id=setup" not in h and "Registered" in h  # already registered: nothing to set up
# B1: a cert.p12 with an RC2-40 certificate bag (Keychain exports) opens in Python but not in the image's zsign: it's saved again as
# 3DES with the same key, certificate and password, the original kept as cert.p12.bak; on upload and at start
import shutil, subprocess as SP
real_run = lambda cmd: SP.Popen(cmd, stdout=SP.DEVNULL, stderr=SP.DEVNULL).wait()  # subprocess.run is zsign's stub here
RC2_OID, TDES_OID = bytes.fromhex("060a2a864886f70d010c0106"), bytes.fromhex("060a2a864886f70d010c0103")
rc2dir = tmp / "rc2src"; rc2dir.mkdir()
if shutil.which("openssl"):
    (rc2dir / "key.pem").write_bytes(k.private_bytes(S.Encoding.PEM, S.PrivateFormat.PKCS8, S.NoEncryption()))
    (rc2dir / "cert.pem").write_bytes(dcrt.public_bytes(S.Encoding.PEM))
    assert real_run(["openssl", "pkcs12", "-export", "-legacy", "-certpbe", "PBE-SHA1-RC2-40", "-inkey", str(rc2dir / "key.pem"), "-in",
                     str(rc2dir / "cert.pem"), "-passout", "pass:rc2-secret", "-out", str(rc2dir / "cert.p12")]) == 0
    rc2_pw = "rc2-secret"
else:  # fixtures/rc2-legacy.p12: the same openssl command, its own key and an "Apple Distribution" certificate to 2126
    shutil.copy(Path(__file__).with_name("fixtures") / "rc2-legacy.p12", rc2dir / "cert.p12"); rc2_pw = "fixture-pw"
rc2 = (rc2dir / "cert.p12").read_bytes()
assert RC2_OID in rc2 and A.p12_opens(rc2, rc2_pw) and A.p12_repacked(p12_of(dcrt), "pw") is None  # AES (cryptography's) is left alone
def repacked_ok(path, pw):
    blob = path.read_bytes()
    assert RC2_OID not in blob and TDES_OID in blob and (path.parent / "cert.p12.bak").read_bytes() == rc2
    (k1, c1, _), (k2, c2, _) = (P12x.load_key_and_certificates(b, pw.encode()) for b in (rc2, blob))
    assert c1 == c2 and k1.private_numbers() == k2.private_numbers()
    if shutil.which("openssl"):  # what zsign's OpenSSL does: no legacy provider, so RC2 fails and 3DES opens
        no_legacy = lambda p: real_run(["openssl", "pkcs12", "-in", str(p), "-noout", "-passin", f"pass:{pw}"])
        assert no_legacy(path) == 0 and no_legacy(path.parent / "cert.p12.bak") != 0
rc2up = tmp / "rc2up"
R = boot(rc2up)
rw = R.app.test_client(); rw.post("/login", data={"password": "sidedrop"})
rw.post("/setup", data={"p12_password": rc2_pw, "files": [(io.BytesIO(rc2), "cert.p12")]}, content_type="multipart/form-data")
assert R.P12_PASSWORD == rc2_pw; repacked_ok(rc2up / "cert.p12", rc2_pw)
rc2start = tmp / "rc2start"; rc2start.mkdir(); (rc2start / "cert.p12").write_bytes(rc2)  # saved before B1, or copied in by hand
R2 = boot(rc2start, P12_PASSWORD=rc2_pw)
R2.heal_signing(); repacked_ok(rc2start / "cert.p12", rc2_pw)
again = (rc2start / "cert.p12").read_bytes(); R2.heal_signing(); assert (rc2start / "cert.p12").read_bytes() == again  # once only
os.environ.pop("P12_PASSWORD")

# B17: registering answers at once. The Apple device add, the profile and the invite stay in the request; re-signing every app runs in
# a thread, and Apps shows the rows still signed with the old profile as Signing… (no INSTALL/UPDATE) until it's done.
b17 = tmp / "b17"; (b17 / "apps").mkdir(parents=True); (b17 / "signed").mkdir()
B = boot(b17, PASSWORD="friends-pass-b17", ADMIN_PASSWORD="admin-pass-b17", SECRET_KEY="b" * 32)
budids = []
B.asc = lambda m, path, **kw: (m == "POST" and path == "/devices" and budids.append(kw["json"]["data"]["attributes"]["udid"]), {"data": []})[1]
B.regen_profile = lambda: B.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": list(budids), "Entitlements": {
    "application-identifier": "TEAM.com.me.*", "com.apple.developer.team-identifier": "TEAM", "get-task-allow": False}}))
B.subprocess.run = lambda cmd, **kw: Path(cmd[cmd.index("-o") + 1]).write_bytes((b17 / "apps" / "Demo.ipa").read_bytes())
shutil.copy(tmp / "apps" / "Demo.ipa", b17 / "apps" / "Demo.ipa")
budids.append("B17-OLD"); B.regen_profile(); B.resign(force=True)  # an iPhone registered before: Demo signed for it
old = time.time() - 60
os.utime(b17 / "signed" / "Demo.ipa", (old, old)); os.utime(B.PROFILE, (old, old))
real_resign, gate, bres = B.resign, threading.Event(), []
def slow_resign(force=False):
    bres.append(force); assert gate.wait(10), "the test never let the resign go"; real_resign(force)
B.resign = slow_resign
b17_idle = lambda: bg_idle(B)
bf = B.app.test_client(); bf.post("/login", data={"password": "friends-pass-b17"})
burl = plistlib.loads(enroll(bf, name="Bea"))["PayloadContent"]["URL"]
bpost = lambda u, udid: B.app.test_client().post(path_qs(u), data=b"\x30\x80" + plistlib.dumps({"UDID": udid, "PRODUCT": "iPhone15,2"}) + b"\x00")
# the friend's path: the 301 comes back while the resign is still blocked; the iPhone is at Apple and in the profile already
t0 = time.monotonic(); r = bpost(burl, "B17-NEW")
assert r.status_code == 301 and r.location.endswith("/?enrolled=" + B.device_token("B17-NEW")) and time.monotonic() - t0 < 5
assert not gate.is_set() and B.resign_bg["running"] and budids == ["B17-OLD", "B17-NEW"] and B.profile_udids() == {"B17-OLD", "B17-NEW"}
# Apps while it signs: the page answers (no wait on the lock), Demo's row says Signing… instead of GET, and no install link to the old build
bh = bf.get("/?enrolled=" + B.device_token("B17-NEW")).data.decode()
assert '<span class="get sgn" aria-label="Signing Demo">Signing…</span>' in bh and 'href="itms-services' not in bh and "data-arm=GET" not in bh
assert B.signing_now() == {"Demo"} and ".get.sgn{cursor:default" in bh
# a second registration while it runs answers at once too, and only asks for one more resign after this one
r = bpost(burl, "B17-TWO"); assert r.status_code == 301 and B.resign_bg["again"] and len(bres) == 1
gate.set(); b17_idle()
assert bres == [True, True], bres  # the one running, then one more for the iPhone that came in meanwhile
bh = bf.get("/?enrolled=" + B.device_token("B17-NEW")).data.decode()
assert "Signing…" not in bh and 'data-arm=GET data-app="Demo"' in bh and 'href="itms-services' in bh and B.signing_now() == set()
# the guest's path: through a one-iPhone invite, the same 301 while the resign is blocked; the invite is used up in the request
gate.clear(); bres.clear()
bboss = B.app.test_client(); assert bboss.get("/?password=admin-pass-b17").location == "/"
bcsrf = re.search(r'name=csrf value="([^"]+)"', bboss.get("/admin/invites").data.decode()).group(1)
btok = re.search(r"new=([\w-]+)$", bboss.post("/admin/invites", data={"do": "new", "name": "Gus", "csrf": bcsrf}).location).group(1)
bg = B.app.test_client(); assert bg.get(f"/invite/{btok}").location == "/?go=setup"
gurl = plistlib.loads(enroll(bg, name=""))["PayloadContent"]["URL"]; assert f"/g/{btok}/" in gurl
t0 = time.monotonic(); r = bpost(gurl, "B17-GUEST")
assert r.status_code == 301 and r.location.endswith("/?enrolled=" + B.device_token("B17-GUEST")) and time.monotonic() - t0 < 5
assert not gate.is_set() and B.resign_bg["running"] and "B17-GUEST" in B.profile_udids() and bres == [True]
assert B.load_json(B.INVITES)[btok].get("udid") == "B17-GUEST"  # invite_use ran in the request
gh17 = bg.get("/?enrolled=" + B.device_token("B17-GUEST")).data.decode()
assert 'aria-label="Signing Demo">Signing…</span>' in gh17 and 'href="itms-services' not in gh17
gate.set(); b17_idle()
assert "Signing…" not in bg.get("/").data.decode()
# a resign that fails still ends the background state (the page goes back to signing on load) and says why in the log
B.resign = lambda force=False: (_ for _ in ()).throw(RuntimeError("zsign broke"))
B.resign_later(); b17_idle()
B.resign = real_resign

# B26: a change to signing itself (SIGNER_VERSION bumped, another group fix dylib) signs every copy again on the next
# resign, as does a copy made before signer stamps (every live copy when B26 deploys); otherwise a copy is left alone
b26 = tmp / "b26"; (b26 / "apps").mkdir(parents=True)
S26 = boot(b26, PASSWORD="friends-pass-b26", ADMIN_PASSWORD="admin-pass-b26", SECRET_KEY="s" * 32)
shutil.copy(tmp / "apps" / "Demo.ipa", b26 / "apps" / "Demo.ipa")
S26.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": ["B26"], "Entitlements": {
    "application-identifier": "TEAM.com.me.*", "com.apple.developer.team-identifier": "TEAM", "get-task-allow": False}}))
signs26 = []
def run26(cmd, **kw):
    signs26.append(cmd[-1]); Path(cmd[cmd.index("-o") + 1]).write_bytes((b26 / "apps" / "Demo.ipa").read_bytes())
S26.subprocess.run = run26
stamp26 = b26 / "signed" / ".Demo.signer"
S26.resign(); assert len(signs26) == 1 and stamp26.read_text() == S26.signer_stamp()
assert [p.name for p in (b26 / "signed").glob("*.ipa")] == ["Demo.ipa"]  # the stamp is not a signed app
S26.resign(); assert len(signs26) == 1, "nothing changed: no sign"
stamp26.unlink(); S26.resign(); assert len(signs26) == 2 and stamp26.exists(), "a copy from before stamps is signed again"
S26.SIGNER_VERSION += 1; S26.resign(); assert len(signs26) == 3, "a SIGNER_VERSION bump signs again"
S26.resign(); assert len(signs26) == 3, "once"
gf26 = b26 / "other-groupfix.dylib"; gf26.write_bytes(S26.GROUPFIX_DYLIB.read_bytes() + b"\x00")
S26.GROUPFIX_DYLIB = gf26; S26.resign(); assert len(signs26) == 4, "another group fix dylib signs again"
S26.resign(); assert len(signs26) == 4
assert S26.signer_stamp().split()[1] == hashlib.sha256(gf26.read_bytes()).hexdigest()
# a sign that fails leaves no stamp (the old copy stays served) and is tried again on the next resign
S26.SIGNER_VERSION += 1
S26.subprocess.run = lambda cmd, **kw: (_ for _ in ()).throw(S26.subprocess.CalledProcessError(1, cmd))
try:
    S26.resign(); assert False, "the failure was swallowed"
except S26.SignFailed:
    pass
assert not stamp26.exists() and (b26 / "signed" / "Demo.ipa").exists()
S26.subprocess.run = run26; S26.resign(); assert len(signs26) == 5 and stamp26.read_text() == S26.signer_stamp()
# B28: a registration that does not end with the UDID in the profile says so (page, log, Manage > iPhones) instead of looping the profile install
b28 = tmp / "b28"; (b28 / "apps").mkdir(parents=True)
K = boot(b28, PASSWORD="friends-pass-b28", ADMIN_PASSWORD="admin-pass-b28", SECRET_KEY="k" * 32)
k_in, k_calls, k_dev = [], [], {"data": []}
def k_asc(m, path, **kw):
    k_calls.append((m, path))
    if m == "GET" and path == "/devices": return k_dev
    if m == "POST" and path == "/devices": raise RuntimeError("App Store Connect POST /devices: 409 already exists")
    return {}
K.asc = k_asc
K.resign_later = lambda: None
K.regen_profile = lambda: K.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": list(k_in)}))
kf = K.app.test_client(); kf.post("/login", data={"password": "friends-pass-b28"})
kurl = plistlib.loads(enroll(kf, name="Kim"))["PayloadContent"]["URL"]
kpost = lambda udid: K.app.test_client().post(path_qs(kurl), data=b"\x30\x80" + plistlib.dumps({"UDID": udid, "PRODUCT": "iPhone9,1"}) + b"\x00")
# POST /devices failing: a readable page naming the reason, not a bare 500; kept for the admin
r = kpost("K-1"); assert r.status_code == 500 and b"409 already exists" in r.data and b"Tell the person who runs SideDrop" in r.data
assert K.load_json(K.REG_ERR)["udid"] == "K-1"
kboss = K.app.test_client(); assert kboss.get("/?password=admin-pass-b28").location == "/"
assert "409 already exists" in kboss.get("/admin/iphones").data.decode()
# a device that exists but is disabled: it is made ENABLED again, and then the profile has it
k_dev["data"] = [{"id": "D1", "attributes": {"udid": "K-2", "status": "DISABLED"}}]
k_patch = []
def k_asc2(m, path, **kw):
    if m == "PATCH": k_patch.append((path, kw["json"]["data"]["attributes"])); k_in.append("K-2"); return {}
    return k_asc(m, path, **kw)
K.asc = k_asc2
r = kpost("K-2"); assert r.status_code == 301 and "enrolled=" in r.location and k_patch == [("/devices/D1", {"status": "ENABLED"})]
assert K.load_json(K.REG_ERR)["udid"] == "K-1"  # another iPhone's success leaves its error
# the profile still without the UDID after regen: a clear error, no 301
k_dev["data"] = [{"id": "D3", "attributes": {"udid": "K-3", "status": "ENABLED"}}]
K.asc = k_asc
r = kpost("K-3"); assert r.status_code == 500 and b"without this iPhone" in r.data and "without this iPhone" in K.load_json(K.REG_ERR)["error"]
# B29: an iPhone Apple is still adding (PROCESSING) is not an error: no profile loop, the invite stays its own, the page says Waiting for
# Apple (no Register form), and once Apple says ENABLED the server makes the profile and signs by itself, no second install
b29 = tmp / "b29"; (b29 / "apps").mkdir(parents=True)
W = boot(b29, PASSWORD="friends-pass-b29", ADMIN_PASSWORD="admin-pass-b29", SECRET_KEY="w" * 32)
w_in, w_status, w_calls, w_signs = [], ["PROCESSING"], [], []
def w_asc(m, path, **kw):
    w_calls.append((m, path))
    if m == "GET" and path == "/devices": return {"data": [{"id": "DW", "attributes": {"udid": "W-1", "status": w_status[0]}}]}
    return {}
W.asc = w_asc
W.resign_later = lambda: w_signs.append(1)
W.regen_profile = lambda: W.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": list(w_in) if w_status[0] == "ENABLED" else []}))
wboss = W.app.test_client(); wboss.get("/?password=admin-pass-b29")
wcsrf = re.search(r'name=csrf value="([^"]+)"', wboss.get("/admin/invites").data.decode()).group(1)
wtok = re.search(r"new=([\w-]+)$", wboss.post("/admin/invites", data=dict(do="new", name="Abram", csrf=wcsrf)).location).group(1)
wg = W.app.test_client(); wg.get(f"/invite/{wtok}")
wurl = plistlib.loads(enroll(wg, name="x"))["PayloadContent"]["URL"]
wpost = lambda: W.app.test_client().post(path_qs(wurl), data=b"\x30\x80" + plistlib.dumps({"UDID": "W-1", "PRODUCT": "iPhone17,3"}) + b"\x00")
r = wpost(); assert r.status_code == 301 and "enrolled=" in r.location and not any(m in ("PATCH", "DELETE") for m, _ in w_calls)
assert "W-1" in W.load_json(W.WAITING) and not W.PROFILE.exists() and not W.REG_ERR.exists() and w_signs == []
wg.get(r.location.replace("https://x.test", ""))  # iOS opens the 301 in Safari: the guest's page
page = wg.get("/").data
assert b"Waiting for Apple" in page and b"Apple is still adding this iPhone" in page and b"Register iPhone" not in page and b'id=regf' not in page
W.save_json(W.DEVICES, {"at": 1, "data": [{"id": "DW", "attributes": {"udid": "W-1", "status": "PROCESSING", "name": "Abram"}}]})
assert "Waiting for Apple" in wboss.get("/admin/iphones").data.decode()
# Apple still processing: a page load asks again, changes nothing; ENABLED: profile made, signing asked, page flips to registered
W.waiting_checked.clear(); wg.get("/"); assert w_signs == [] and "W-1" in W.load_json(W.WAITING)
w_status[0] = "ENABLED"; w_in.append("W-1"); W.waiting_checked.clear(); n_posts = len([c for c in w_calls if c[0] == "POST"])
page = wg.get("/").data
assert w_signs == [1] and W.load_json(W.WAITING) == {} and b"Waiting for Apple" not in page and b"Registered" in page and len([c for c in w_calls if c[0] == "POST"]) == n_posts
# a used invite whose UDID is missing from the profile shows Waiting, not Register
W.save_json(W.WAITING, {"W-1": {"name": "Abram", "at": 1}}); W.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": []})); w_status[0] = "PROCESSING"; W.waiting_checked.clear()
page = wg.get("/").data; assert b"Waiting for Apple" in page and b"Register iPhone" not in page
# F51: with no page load, the background thread asks Apple again: once ENABLED, the profile is made with it, signing asked, and
# the thread ends with WAITING empty
W.WAITING_EVERY = 0.05; w_signs.clear(); w_status[0] = "ENABLED"; W.waiting_checked.clear(); W.waiting_watch()
w_end = time.time() + 20
while (W.load_json(W.WAITING) or W.waiting_bg["running"]) and time.time() < w_end: time.sleep(0.05)
assert W.load_json(W.WAITING) == {} and "W-1" in W.profile_udids() and w_signs == [1] and not W.waiting_bg["running"]
W.WAITING_EVERY = 300
# B31: an iPhone ENABLED at Apple but missing from the profile, and not in WAITING: the profile is made again and signing asked,
# at most once an hour
b31 = tmp / "b31"; (b31 / "apps").mkdir(parents=True)
P = boot(b31, PASSWORD="friends-pass-b31", ADMIN_PASSWORD="admin-pass-b31", SECRET_KEY="p" * 32)
p_enabled, p_regens, p_signs = ["P-1"], [], []
P.asc = lambda m, path, **kw: {"data": [{"id": f"D{u}", "attributes": {"udid": u, "status": "ENABLED"}} for u in p_enabled]} if (m, path) == ("GET", "/devices") else {}
P.resign_later = lambda: p_signs.append(1)
def p_regen():
    p_regens.append(1); P.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": list(p_enabled)}))
P.regen_profile = p_regen
P.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": ["P-1"]}))
P.profile_catch_up(); assert p_regens == [] and p_signs == []  # the profile has every enabled iPhone: nothing to do
p_enabled.append("P-2"); assert P.load_json(P.WAITING) == {}
P.profile_catch_up(); assert p_regens == [] and p_signs == []  # asked Apple under an hour ago
P.profile_checked[0] = 0; pb = P.app.test_client(); pb.post("/login", data={"password": "friends-pass-b31"})
assert pb.post("/check").status_code == 200 and p_regens == [1] and p_signs == [1] and P.profile_udids() == {"P-1", "P-2"}
# an enabled Apple TV is not an iPhone missing from the iOS profile: no regen for it every hour
p_enabled.append("TV-1"); P.profile_checked[0] = 0
P.asc = lambda m, path, **kw: {"data": [{"id": f"D{u}", "attributes": {"udid": u, "status": "ENABLED", "deviceClass": "APPLE_TV" if u.startswith("TV") else "IPHONE"}}
                                        for u in p_enabled]} if (m, path) == ("GET", "/devices") else {}
P.profile_catch_up(); assert p_regens == [1]
# F39: regen_profile makes the iOS profile of iPhones only (Apple refuses one with an Apple TV) and a tvOS one of Apple TVs only
b39 = tmp / "f39"; (b39 / "apps").mkdir(parents=True)
T = boot(b39, PASSWORD="friends-pass-f39", ADMIN_PASSWORD="admin-pass-f39", SECRET_KEY="t" * 32, BUNDLE_ID="com.me.app")
T.cert_id = lambda: "C1"
t_dev, t_calls, t_live, t_asked = [], [], {}, [""]  # t_asked: the name the last profile lookup asked for; t_live: the profiles at Apple {id: (name, type, device ids)}
def t_asc(m, path, **kw):
    t_calls.append((m, path))
    if path == "/bundleIds": return {"data": [{"id": "B1", "attributes": {"identifier": "com.me.app"}}]}
    if path == "/devices": return {"data": [{"id": i, "attributes": {"status": "ENABLED", "deviceClass": c, "udid": i}} for i, c in t_dev]}
    if m == "GET" and path == "/profiles":  # a loose filter: every profile sharing the asked name's first word
        t_asked[0] = kw["params"]["filter[name]"]
        return {"data": [{"id": k, "attributes": {"name": v[0]}} for k, v in t_live.items() if v[0].split()[0] == t_asked[0].split()[0]]}
    if m == "DELETE":
        assert t_live[path.split("/")[-1]][0] == t_asked[0], "a profile deleted while making another"
        t_live.pop(path.split("/")[-1]); return {}
    if m == "POST" and path == "/profiles":
        d = kw["json"]["data"]; ids = [x["id"] for x in d["relationships"]["devices"]["data"]]
        classes = {c for i, c in t_dev if i in ids}
        if not ids: raise RuntimeError("409 ENTITY_ERROR.RELATIONSHIP.REQUIRED")
        if classes - ({"APPLE_TV"} if d["attributes"]["profileType"] == "TVOS_APP_ADHOC" else {"IPHONE", "IPAD", "IPOD"}):
            raise RuntimeError("409 Invalid deviceClass for profile type.")
        pid = f"P{len(t_calls)}"; t_live[pid] = (d["attributes"]["name"], d["attributes"]["profileType"], ids)
        return {"data": {"attributes": {"profileContent": T.base64.b64encode(plistlib.dumps({"ProvisionedDevices": ids})).decode()}}}
    return {}
T.asc = t_asc
t_dev[:] = [("I1", "IPHONE"), ("I2", "IPHONE")]
T.regen_profile()  # no Apple TV: the iOS profile only, no tvOS one asked for
assert T.profile_udids() == {"I1", "I2"} and not T.TV_PROFILE.exists() and [v[1] for v in t_live.values()] == ["IOS_APP_ADHOC"]
t_dev.append(("TV1", "APPLE_TV"))
T.regen_profile()  # an enabled Apple TV: the iOS profile goes on without it, and a tvOS profile holds it
assert T.profile_udids() == {"I1", "I2"} and plistlib.loads(T.TV_PROFILE.read_bytes())["ProvisionedDevices"] == ["TV1"]
assert sorted(t_live.values()) == [("sidedrop adhoc", "IOS_APP_ADHOC", ["I1", "I2"]), ("sidedrop tvos adhoc", "TVOS_APP_ADHOC", ["TV1"])]
T.regen_profile(); assert len(t_live) == 2  # made again, each replacing its own (the iOS one's name filter left the tvOS one alone)
t_dev.pop()
T.regen_profile()  # the Apple TV turned off: its profile is gone, at Apple and here; the iOS one stays
assert not T.TV_PROFILE.exists() and [v[1] for v in t_live.values()] == ["IOS_APP_ADHOC"] and T.profile_udids() == {"I1", "I2"}
t_live["X"] = ("sidedrop tvos adhoc", "TVOS_APP_ADHOC", ["TV1"]); t_dev.append(("TV1", "APPLE_TV"))
def t_asc_tv_down(m, path, **kw):
    if m == "POST" and kw["json"]["data"]["attributes"].get("profileType") == "TVOS_APP_ADHOC":
        raise RuntimeError("App Store Connect POST /profiles: 503")
    return t_asc(m, path, **kw)
T.asc = t_asc_tv_down
T.regen_profile()  # Apple failing the tvOS profile does not fail the iOS one (an iPhone registration goes on)
assert T.profile_udids() == {"I1", "I2"} and not T.TV_PROFILE.exists()
# F41: a tvOS app (Info.plist DTPlatformName appletvos) is signed with the Apple TVs' profile, its entitlements from it, and
# never gets the iOS-only group fix; an iOS app keeps the iOS profile. No Apple TV registered: sign_ipa refuses the tvOS app,
# and resign skips it so the iPhone apps still sign; the tvOS profile changing signs the tvOS app again, not the iOS one
b41 = tmp / "f41"; (b41 / "apps").mkdir(parents=True)
V = boot(b41, PASSWORD="friends-pass-f41", ADMIN_PASSWORD="admin-pass-f41", SECRET_KEY="v" * 32, BUNDLE_ID="com.me.*")
def v_prof(team):
    return plistlib.dumps({"ProvisionedDevices": [team], "Entitlements": {"application-identifier": f"{team}.com.me.*",
        "com.apple.developer.team-identifier": team, "keychain-access-groups": [f"{team}.*"], "get-task-allow": False}})
V.PROFILE.write_bytes(v_prof("IOS"))
for v_name, v_plat in (("TVApp", "appletvos"), ("PhoneApp", "iphoneos")):
    with zipfile.ZipFile(b41 / "apps" / f"{v_name}.ipa", "w") as z:
        z.writestr(f"Payload/{v_name}.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": f"com.me.{v_name.lower()}",
            "CFBundleExecutable": v_name, "DTPlatformName": v_plat}))
        z.writestr(f"Payload/{v_name}.app/{v_name}", macho(probe_ents))  # an original with groups: an iOS app gets the fix
assert V.is_tvos_ipa(b41 / "apps" / "TVApp.ipa") and not V.is_tvos_ipa(b41 / "apps" / "PhoneApp.ipa")
assert not V.is_tvos_ipa(tmp / "apps" / "Demo.ipa") and not V.is_tvos_ipa(tmp / "not-there.ipa")  # no DTPlatformName: iOS
v_signs = []
def v_run(cmd, **kw):
    v_signs.append((Path(cmd[cmd.index("-o") + 1]).name, Path(cmd[cmd.index("-m") + 1]), "-l" in cmd, plistlib.loads(Path(cmd[cmd.index("-e") + 1]).read_bytes())))
    Path(cmd[cmd.index("-o") + 1]).write_bytes(b"signed")
V.subprocess.run = v_run
try:
    V.sign_ipa(b41 / "apps" / "TVApp.ipa", b41 / "tv-signed.ipa"); raise AssertionError("signed with no tvOS profile")
except V.SignFailed as e:
    assert str(e) == "Couldn't sign TVApp: it is an Apple TV app, and no Apple TV is registered", str(e)
assert v_signs == [] and not list(b41.glob(".tv-signed.ipa*"))
V.resign()  # the tvOS app is skipped, the iOS one after it still signs
assert [(n, m, l) for n, m, l, _ in v_signs] == [("PhoneApp.ipa", V.PROFILE, True)], v_signs
assert v_signs[0][3]["application-identifier"] == "IOS.com.me.phoneapp" and not (b41 / "signed" / "TVApp.ipa").exists()
V.TV_PROFILE.write_bytes(v_prof("TVT")); v_signs.clear()
V.resign()  # an Apple TV registered: the tvOS app signs with its profile and entitlements, no group fix
assert [(n, m, l) for n, m, l, _ in v_signs] == [("TVApp.ipa", V.TV_PROFILE, False)], v_signs
assert v_signs[0][3]["application-identifier"] == "TVT.com.me.tvapp" and v_signs[0][3]["keychain-access-groups"] == ["TVT.com.me.tvapp"]
v_signs.clear(); V.resign(); assert v_signs == [], "nothing changed: no sign"
os.utime(V.TV_PROFILE, (time.time() + 5, time.time() + 5)); V.resign()  # the tvOS profile made again: the tvOS app only
assert [n for n, *_ in v_signs] == ["TVApp.ipa"], v_signs
# F40: an Apple TV is registered by its UDID (no profile, no Safari): by the admin on Manage > Apple TVs or a friend on Settings >
# Apple TV. Apple sets deviceClass from its own records, so a UDID that isn't a real Apple TV's is turned off again and refused;
# an invite's guest registers one Apple TV; Manage > iPhones leaves Apple TVs out
b40 = tmp / "f40"; (b40 / "apps").mkdir(parents=True)
X = boot(b40, PASSWORD="friends-pass-f40", ADMIN_PASSWORD="admin-pass-f40", SECRET_KEY="x" * 32, BUNDLE_ID="com.me.app")
TV_A, TV_B, TV_C, FAKE = "a" * 40, "00008110-001C5A3E2E91801E", "b" * 40, "c" * 40
x_real = {TV_A: "APPLE_TV", TV_B: "APPLE_TV", TV_C: "APPLE_TV"}  # what Apple's records say each UDID is (anything else: IPOD)
x_dev, x_calls, x_signs, x_new = [{"id": "DI1", "attributes": {"udid": "I-1", "name": "Sam iPhone", "status": "ENABLED", "deviceClass": "IPHONE"}}], [], [], ["ENABLED"]
def x_asc(m, path, **kw):
    x_calls.append((m, path, kw))
    if m == "GET" and path == "/devices":
        u = kw["params"].get("filter[udid]")
        return {"data": [dict(d, attributes=dict(d["attributes"])) for d in x_dev if u in (None, d["attributes"]["udid"])]}
    if m == "POST" and path == "/devices":
        a = kw["json"]["data"]["attributes"]
        assert a["platform"] == "IOS"
        d = {"id": f"D{len(x_dev)}", "attributes": {"udid": a["udid"], "name": a["name"], "status": x_new[0], "deviceClass": x_real.get(a["udid"], "IPOD")}}
        x_dev.append(d); return {"data": dict(d, attributes=dict(d["attributes"]))}
    if m == "PATCH":
        next(d for d in x_dev if d["id"] == path.split("/")[-1])["attributes"].update(kw["json"]["data"]["attributes"]); return {}
    return {}
X.asc = x_asc
X.regen_profile = lambda: X.TV_PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": [d["attributes"]["udid"] for d in x_dev
    if d["attributes"]["status"] == "ENABLED" and d["attributes"]["deviceClass"] == "APPLE_TV"]}))
X.resign_later = lambda: x_signs.append(1)
assert X.clean_udid(" " + TV_A.upper() + " ") == TV_A and X.clean_udid(TV_B.lower()) == TV_B and X.clean_udid("12345") is None and X.clean_udid("") is None
xboss = X.app.test_client(); xboss.get("/?password=admin-pass-f40")
xpage = xboss.get("/admin/apple-tvs").data.decode()
xcsrf = re.search(r'name=csrf value="([^"]+)"', xpage).group(1)
assert "Register Apple TV" in xpage and "pymobiledevice3 remote rsd-info --remotepairing" in xpage and "UniqueDeviceID" in xpage and "Xcode" in xpage
assert "Apple Configurator" in xpage and "No Apple TVs registered yet" in xboss.get("/admin/devices.json?kind=tv").get_json()["html"]
xadd = lambda cl, udid, name="Office TV", url="/admin/apple-tvs", csrf=None: cl.post(url, data=dict(name=name, udid=udid, csrf=csrf or xcsrf))
r = xadd(xboss, "not-a-udid"); assert r.status_code == 200 and "isn&#39;t a UDID" in r.data.decode() and not any(c[0] == "POST" for c in x_calls)
r = xadd(xboss, TV_A); assert r.location == "/admin/apple-tvs?done=tv-added", r.location
assert X.tv_profile_udids() == {TV_A} and x_signs == [1] and X.load_json(X.TV_WAITING) == {}
xpage = xboss.get(r.location).data.decode()
assert "Registered. Apple TV apps are being signed for it." in xpage and "Office TV" in xpage and "1 of 100 Apple TV slots used" in xpage
xtv = next(d["id"] for d in x_dev if d["attributes"]["udid"] == TV_A)
iph = xboss.get("/admin/iphones").data.decode(); assert "Sam iPhone" in iph and "Office TV" not in iph  # iPhones lists iPhones only
assert "Office TV" not in xboss.get("/admin/devices.json").get_json()["html"] and "Office TV" in xboss.get("/admin/devices.json?kind=tv").get_json()["html"]
assert "/admin/apple-tvs" not in xboss.get("/admin").data.decode() and X.manage_iphone_count() == 1  # F49: no Apple TVs row on Manage
# F49: Manage Apple TVs is the Pair Apple TV page's row (same URL as the old Manage > Apple TVs); Back goes Pair <- Manage Apple TVs <- a TV
h = xboss.get("/admin/apple-tvs/pair").data.decode()
assert '<a class="row mrow" href=/admin/apple-tvs data-push>' in h[h.index("id=tvManage"):] and re.search(r"Manage Apple TVs</div><span class=val>1 of 100<", h)
assert 'class="bar back" href="/#appletv"' in h and "Pair Apple TV</div>" not in xpage
assert 'class="bar back" href="/admin/apple-tvs/pair"' in xpage and "<h1>Manage Apple TVs</h1>" in xpage
assert 'class="bar back" href="/admin/apple-tvs"' in xboss.get(f"/admin/apple-tv/{xtv}").data.decode()
# a UDID Apple doesn't know as an Apple TV: registered as IPOD, so turned off again and refused; an iPhone's UDID: refused, nothing made
n = len(x_dev); r = xadd(xboss, FAKE)
assert "Apple doesn&#39;t know this UDID as an Apple TV (it took it as an iPod touch)" in r.data.decode() and len(x_dev) == n + 1
assert x_dev[-1]["attributes"]["status"] == "DISABLED" and FAKE not in X.tv_profile_udids() and FAKE in r.data.decode()  # the form keeps what was typed
x_dev[0]["attributes"]["udid"] = "e" * 40; n_posts = len([c for c in x_calls if c[0] == "POST"])
r = xadd(xboss, "e" * 40); assert "Apple has this UDID as an iPhone, not an Apple TV" in r.data.decode() and len([c for c in x_calls if c[0] == "POST"]) == n_posts
# rename and the switch, as on iPhones
X.fetch_devices()
assert "Office TV" in xboss.get(f"/admin/apple-tv/{xtv}").data.decode()
r = xboss.post(f"/admin/apple-tv/{xtv}", data=dict(name="  Den   TV ", csrf=xcsrf)); assert r.location == f"/admin/apple-tv/{xtv}?done=renamed"
assert next(d for d in x_dev if d["id"] == xtv)["attributes"]["name"] == "Den TV" and "Den TV" in xboss.get(r.location).data.decode()
assert xboss.get("/admin/apple-tv/DI1").status_code == 200 and "This Apple TV isn't in the saved list" in xboss.get("/admin/apple-tv/DI1").data.decode()
X.resign_all = lambda: None
d = xboss.post("/admin/device", data=dict(id=xtv, status="DISABLED", json="1", kind="tv", csrf=xcsrf)).get_json()
assert d["ok"] and "drow off" in d["html"] and "Den TV" in d["html"] and "Sam iPhone" not in d["html"]
assert next(x for x in x_dev if x["id"] == xtv)["attributes"]["status"] == "DISABLED"
X.regen_profile(); assert TV_A not in X.tv_profile_udids()  # what resign_all does in the background
# a friend: Settings > Apple TV registers one; a turned-off one is the admin's to turn on; Apple still adding: waiting, then done
xf = X.app.test_client(); xf.get("/?password=friends-pass-f40")
assert 'href=/apple-tv data-push' in xf.get("/").data.decode()
fp = xf.get("/apple-tv").data.decode(); fcsrf = re.search(r'name=csrf value="([^"]+)"', fp).group(1)
assert "Register Apple TV" in fp and 'value="Apple TV"' in fp and xf.get("/admin/apple-tvs").status_code == 302
assert "/admin/apple-tvs/pair" not in fp and "id=tvPair" not in fp and "Pair one with the server" not in xf.get("/").data.decode()  # F45: the admin's only
assert xf.post("/apple-tv", data=dict(name="TV", udid=TV_B, csrf="wrong")).status_code == 403
r = xadd(xf, TV_A, url="/apple-tv", csrf=fcsrf); assert "registered but turned off" in r.data.decode() and TV_A not in X.tv_profile_udids()
x_new[0] = "PROCESSING"; x_signs.clear()
r = xadd(xf, TV_B.lower(), name="Lounge", url="/apple-tv", csrf=fcsrf); assert r.location == "/apple-tv?done=tv-waiting", r.data
assert "still adding it" in xf.get(r.location).data.decode() and TV_B in X.load_json(X.TV_WAITING) and TV_B not in X.tv_profile_udids() and x_signs == []
X.tv_checked.clear(); xf.get("/apple-tv"); assert TV_B in X.load_json(X.TV_WAITING) and x_signs == []  # still PROCESSING: nothing changes
next(d for d in x_dev if d["attributes"]["udid"] == TV_B)["attributes"]["status"] = "ENABLED"
xf.get("/apple-tv"); assert TV_B in X.load_json(X.TV_WAITING), "asked Apple again within the minute"
X.tv_checked.clear(); X.retry_tv_waiting(); assert X.load_json(X.TV_WAITING) == {} and TV_B in X.tv_profile_udids() and x_signs == [1]
r = xadd(xboss, TV_A, name="Den TV"); assert r.location == "/admin/apple-tvs?done=tv-added" and TV_A in X.tv_profile_udids()  # the admin turns it on again
# an invite's guest registers one Apple TV; the second is refused
x_new[0] = "ENABLED"
xtok = re.search(r"new=([\w-]+)$", xboss.post("/admin/invites", data=dict(do="new", name="Abram", csrf=xcsrf)).location).group(1)
xg = X.app.test_client(); xg.get(f"/invite/{xtok}")
gp = xg.get("/apple-tv").data.decode(); gcsrf = re.search(r'name=csrf value="([^"]+)"', gp).group(1)
assert "Abram&#39;s Apple TV" in gp and xg.get("/admin/apple-tvs").status_code == 403
r = xadd(xg, TV_C, name="Abram's Apple TV", url="/apple-tv", csrf=gcsrf); assert r.location == "/apple-tv?done=tv-added"
assert X.load_invites()[xtok]["tv"] == {"udid": TV_C, "name": "Abram's Apple TV"} and TV_C in X.tv_profile_udids()
gp = xg.get("/apple-tv").data.decode(); assert "Your Apple TV" in gp and "Register Apple TV" not in gp
n = len(x_dev); r = xadd(xg, "f" * 40, url="/apple-tv", csrf=gcsrf); assert "Your Apple TV" in r.data.decode() and len(x_dev) == n and not any(c[2].get("params", {}).get("filter[udid]") == "f" * 40 for c in x_calls)
# the Apple TV slots: 100 a membership year, counted apart from the iPhones
x_dev.extend({"id": f"T{i}", "attributes": {"udid": f"{i:040x}", "status": "DISABLED", "deviceClass": "APPLE_TV"}} for i in range(100 - len(X.tv_rows(x_dev))))
n = len(x_dev); r = xadd(xboss, "9" * 40); assert "All 100 Apple TV slots are used" in r.data.decode() and len(x_dev) == n
# F42: the Apps tab's Apple TV section: a tvOS app is Download IPA plus the commands that install it from a computer paired with
# the Apple TV, never the iPhone GET (itms-services); only the admin, an invite's guest with its Apple TV, or a friend who
# registered one sees it
X.SIGNED.mkdir(exist_ok=True)
for v_name, v_plat, v_title in (("Couch Game", "appletvos", "Couch Game"), ("PhoneApp", "iphoneos", "Phone App")):
    with zipfile.ZipFile(X.SIGNED / f"{v_name}.ipa", "w") as z:
        z.writestr(f"Payload/{v_name}.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": "com.me.x", "CFBundleDisplayName": v_title,
            "CFBundleShortVersionString": "2.1", "DTPlatformName": v_plat}))
import html
tv_dl = lambda h: html.unescape(re.search(r'href="https://x\.test(/tv/[^"]+)"', h).group(1))
xn = X.app.test_client(); xn.get("/?password=friends-pass-f40"); h = xn.get("/").data.decode()  # a friend with no Apple TV
assert "Phone App" in h and h.count('aria-label="Register first"') == 1 and "Couch Game" not in h and "id=tvapps" not in h and "devicectl" not in h
for cl, udid in ((xf, TV_B), (xg, TV_C)):  # F44b: a friend gets Download IPA, no INSTALL and no commands to copy
    h = cl.get("/").data.decode()
    assert "id=tvapps" in h and "DOWNLOAD IPA" in h and h.count('aria-label="Register first"') == 1  # the iPhone app's row only
    assert "copyCmd" not in h and "devicectl" not in h and "data-go" not in h and "id=tvi" not in h and "computer paired with your Apple TV" in h
    assert "PhoneApp.ipa" not in h and "Pair an Apple TV with the server" not in h
    assert "id=t-appletv" not in h and "href=#appletv" not in h and "href=/apple-tv data-push" in h  # F48: no Apple TV tab; Settings > Apple TV unchanged
h = xboss.get("/").data.decode()  # F48: the admin, nothing paired yet: the Apple TV tab, not the Apps tab's section
tvt = h[h.index("id=t-appletv"):]; tvt = tvt[:tvt.index("</section>")]
assert "id=tvapps" not in h and "Couch Game" in tvt and "Couch Game" not in h[h.index("id=t-apps"):h.index("id=t-appletv")] and "data-go" not in h
assert tvt.index("id=tvadd") < tvt.index('action=/admin/apps') < tvt.index("Couch Game") < tvt.index("id=tvPairTab")  # Add IPA, the apps, then Pair Apple TV
assert "No Apple TV is paired with the server yet" in tvt and "<div>Pair Apple TV</div>\n<span class=val>0 paired</span>" in tvt
r = xn.get(tv_dl(h)); assert r.status_code == 200 and r.headers["Content-Disposition"].startswith("attachment") and r.data.startswith(b"PK")
assert r.headers["Content-Type"] == "application/octet-stream" and xn.get(tv_dl(h), headers={"Range": "bytes=0-1"}).status_code == 206  # B38
assert re.search(r'<a class="get blue xdl" href="https://x\.test/tv/Couch%20Game\.ipa\?[^"]+" target=_blank aria-label="Download Couch Game">DOWNLOAD IPA</a>', tvt)  # B38: Apple TV tab
for cl in (xf, xg):  # B38: and a friend's Apple TV section on the Apps tab
    assert re.search(r'<a class="get blue xdl" href="https://x\.test/tv/[^"]+" target=_blank aria-label="Download [^"]+">DOWNLOAD IPA</a>', cl.get("/").data.decode())
assert xn.get(tv_dl(h).split("?")[0]).status_code == 403  # the link is signed
assert xn.get(tv_dl(h.replace("Couch%20Game.ipa", "PhoneApp.ipa"))).status_code in (403, 404)  # only an Apple TV app (and the signature names the file)
assert xn.get(X.signed_url("/tv/PhoneApp.ipa").replace("https://x.test", "")).status_code == 404
next(d for d in x_dev if d["attributes"]["udid"] == TV_B)["attributes"]["status"] = "DISABLED"; X.regen_profile()
assert "id=tvapps" not in xf.get("/").data.decode()  # the friend's Apple TV turned off: no tvOS app is signed for it
# F43: Manage > Your IPAs uploads the admin's own IPAs into apps/ (the Files page's background upload, json=1), lists them with
# Delete and signs them at once: an iOS one with the iPhones' profile, a tvOS one (DTPlatformName appletvos) with the Apple
# TVs', each in its own section of the Apps tab; Delete takes the IPA and its signed copy; a non-IPA or a source's name is refused
x_ents = {"application-identifier": "TEAM.com.me.app", "com.apple.developer.team-identifier": "TEAM", "keychain-access-groups": ["TEAM.*"], "get-task-allow": False}
X.PROFILE.write_bytes(plistlib.dumps({"ProvisionedDevices": ["I-1"], "Entitlements": x_ents}))
X.TV_PROFILE.write_bytes(plistlib.dumps(dict(plistlib.loads(X.TV_PROFILE.read_bytes()), Entitlements=x_ents)))
z_signs, z_run = [], X.subprocess.run
def z_copy(cmd, **kw):
    z_signs.append((Path(cmd[cmd.index("-o") + 1]).name, Path(cmd[cmd.index("-m") + 1])))
    Path(cmd[cmd.index("-o") + 1]).write_bytes(Path(cmd[-1]).read_bytes())
X.subprocess.run = z_copy
def z_ipa(title, plat):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(f"Payload/{title}.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": f"com.me.{title.lower()}", "CFBundleDisplayName": title,
            "CFBundleShortVersionString": "1.0", "DTPlatformName": plat}))
    return io.BytesIO(b.getvalue())
mp = xboss.get("/admin/apps").data.decode()
assert "No IPAs uploaded yet." in mp and 'x.open("POST","/admin/apps")' in mp and 'accept=".ipa"' in mp and "Choose IPAs" in mp
assert "<div>Your IPAs</div><span class=val>0</span>" in xboss.get("/admin").data.decode()
zup = lambda f, name: xboss.post("/admin/apps", data={"csrf": xcsrf, "json": "1", "files": [(f, name)]}, content_type="multipart/form-data")
for z_title, z_plat in (("Lamp", "iphoneos"), ("Sofa", "appletvos")):
    r = zup(z_ipa(z_title, z_plat), f"{z_title}.ipa"); d = r.get_json()
    assert r.status_code == 200 and d["name"] == f"{z_title}.ipa" and f'data-file="{z_title}.ipa"' in d["html"], (r.status_code, d)
    assert (X.APPS / f"{z_title}.ipa").exists() and ("Apple TV ·" if z_plat == "appletvos" else "iPhone ·") in d["html"]
deadline = time.monotonic() + 10  # signed in the background at once, no page load needed
while not all(X.own_ipa_state(X.APPS / f"{n}.ipa") == "Signed" for n in ("Lamp", "Sofa")) and time.monotonic() < deadline:
    threading.Event().wait(.02)
assert sorted(z_signs) == [("Lamp.ipa", X.PROFILE), ("Sofa.ipa", X.TV_PROFILE)], z_signs
assert (X.SIGNED / "Lamp.ipa").exists() and (X.SIGNED / "Sofa.ipa").exists()
mp = xboss.get("/admin/apps").data.decode()
assert mp.count("· Signed</small>") == 2 and "No IPAs uploaded yet." in mp and re.search(r"id=fnone hidden", mp)
assert "<div>Your IPAs</div><span class=val>2</span>" in xboss.get("/admin").data.decode()
z_resign, X.resign = X.resign, lambda force=False: (_ for _ in ()).throw(X.SignFailed("Couldn't sign Bulb: zsign exited with 2"))
(X.APPS / "Bulb.ipa").write_bytes(z_ipa("Bulb", "iphoneos").getvalue()); X.sign_uploads()  # a failed signing says so, not Signing… for ever
assert X.own_ipa_state(X.APPS / "Bulb.ipa") == "Couldn't sign Bulb: zsign exited with 2" and X.own_ipa_state(X.APPS / "Lamp.ipa") == "Signed"
X.resign = z_resign; (X.APPS / "Bulb.ipa").unlink(); X.sign_uploads(); assert X.own_sign_error["text"] == ""
h = xboss.get("/").data.decode(); tv_at = h.index("id=t-appletv")
assert -1 < h.index("Lamp") < tv_at < h.index("Sofa"), "Lamp in the iPhone apps, Sofa on the Apple TV tab (F48)"
assert "/tv/Sofa.ipa" in h[tv_at:] and "Lamp.ipa" not in h[tv_at:]
r = zup(io.BytesIO(b"hello"), "notes.txt"); assert r.status_code == 400 and "isn't an IPA" in r.get_json()["error"]
r = zup(io.BytesIO(b"not a zip"), "Fake.ipa"); assert r.status_code == 400 and "isn't an IPA" in r.get_json()["error"] and not (X.APPS / "Fake.ipa").exists()
(X.APPS / ".com.me.synced.version").write_text("3"); (X.APPS / "com.me.synced.ipa").write_bytes(z_ipa("Synced", "iphoneos").getvalue())
r = zup(z_ipa("Lamp", "iphoneos"), "com.me.synced.ipa"); assert r.status_code == 400 and "App Sources" in r.get_json()["error"]
assert "com.me.synced" not in xboss.get("/admin/apps").data.decode()  # App Sources' downloads aren't listed here
assert not list(X.APPS.glob(".*.upload"))
r = xboss.post("/admin/apps", data={"csrf": xcsrf, "files": [(z_ipa("Lamp", "iphoneos"), "Lamp.ipa")]}, content_type="multipart/form-data")
assert r.location == "/admin/apps?done=files"  # the form post without JavaScript, replacing Lamp.ipa
assert xf.post("/admin/apps", data={"csrf": fcsrf, "json": "1"}).status_code == 403 and xf.post("/admin/apps/delete", data={"csrf": fcsrf, "name": "Lamp.ipa"}).status_code == 403
assert xboss.post("/admin/apps/delete", data={"csrf": xcsrf, "name": "com.me.synced.ipa"}).status_code == 404
assert xboss.post("/admin/apps/delete", data={"csrf": xcsrf, "name": "../signed/Lamp.ipa"}).status_code == 404
for n in ("Sofa", "Lamp"):
    r = xboss.post("/admin/apps/delete", data={"csrf": xcsrf, "name": f"{n}.ipa"}); assert r.location == "/admin/apps?done=ipa-deleted"
    assert not (X.APPS / f"{n}.ipa").exists() and not (X.SIGNED / f"{n}.ipa").exists() and not X.signer_stamp_file(X.SIGNED / f"{n}.ipa").exists()
assert "Deleted, with its signed copy." in xboss.get("/admin/apps?done=ipa-deleted").data.decode()
h = xboss.get("/").data.decode(); assert "Sofa" not in h and "Lamp" not in h
X.subprocess.run = z_run
# B32: Apple lists at most 200 devices a page and names the next page in links.next: fetch_devices follows it, so an account
# with more than 200 (iPhones, Apple TVs, turned-off ones) gets them all and the Apple TV slot check counts every one
y_dev = [{"id": f"Y{i}", "attributes": {"udid": f"{i:040x}", "status": "DISABLED", "deviceClass": "APPLE_TV" if i % 2 else "IPHONE"}} for i in range(250)]
y_calls = []
def y_asc(m, path, **kw):
    y_calls.append((m, path, kw))
    if (m, path) == ("GET", "/devices"):
        assert kw["params"] == {"filter[platform]": "IOS", "limit": 200}
        return {"data": y_dev[:200], "links": {"self": X.ASC_BASE + "/devices", "next": X.ASC_BASE + "/devices?cursor=Mg.AMg&limit=200&filter%5Bplatform%5D=IOS"}}
    if (m, path) == ("GET", "/devices?cursor=Mg.AMg&limit=200&filter%5Bplatform%5D=IOS"):
        assert "params" not in kw  # the next link already carries the query
        return {"data": y_dev[200:], "links": {"self": X.ASC_BASE + path}}
    raise AssertionError((m, path))
X.asc = y_asc
assert [d["id"] for d in X.fetch_devices()] == [d["id"] for d in y_dev] and len(y_calls) == 2
assert len(X.cached_devices()[0]) == 250 and len(X.tv_rows(X.cached_devices()[0])) == 125
# F44a: Pair Apple TV. pymobiledevice3 is stubbed: Find is replaced, and the pairing child is a fake that asks for the PIN as
# tvpair's real child does (PIN?), takes 4711, writes a record where pymobiledevice3 would ($XDG_DATA_HOME) and prints PAIRED.
import sys
T = X.tvpair
def p_name(n): return b"".join(bytes([len(p)]) + p.encode() for p in n.split(".")) + b"\0"
def p_rr(name, rtype, rdata): return p_name(name) + struct.pack(">HHIH", rtype, 1, 10, len(rdata)) + rdata
P_INST, P_HOST = "Office TV._remotepairing-manual-pairing._tcp.local", "Office-TV.local"
p_txt = b"".join(bytes([len(s)]) + s for s in (b"name=r/office/tv", b"identifier=PAIR-ID-1", b"ver=24"))
p_ans = struct.pack(">HHHHHH", 7, 0x8400, 0, 1, 0, 4) + p_rr(T.SERVICE, T.PTR, p_name(P_INST)) + \
    p_rr(P_INST, T.SRV, struct.pack(">HHH", 0, 0, 49153) + p_name(P_HOST)) + p_rr(P_INST, T.TXT, p_txt) + \
    p_rr(P_HOST, T.AAAA, bytes.fromhex("fe80000000000000" + "10ffe2d7d0e58fe4")) + p_rr(P_HOST, T.A, bytes([192, 168, 0, 20]))
p_recs = T.dns_records(p_ans)
assert T.pairable(p_recs) == [{"name": "r/office/tv", "identifier": "PAIR-ID-1", "address": "192.168.0.20", "port": 49153}]
assert T.pairable(p_recs[:1]) == [] and T.missing_questions(p_recs[:1]) == [(P_INST, T.SRV), (P_INST, T.TXT)]
assert T.missing_questions(p_recs[:3]) == [(P_HOST, T.A)] and T.dns_records(p_ans[:40]) == [] and T.dns_records(b"\0" * 12) == []
q = T.dns_query([(T.SERVICE, T.PTR)]); assert q[2:12] == bytes([0, 0, 0, 1, 0, 0, 0, 0, 0, 0]) and q.endswith(p_name(T.SERVICE) + b"\0\x0c\0\x01")
P_FAKE = """import os, plistlib, sys
from pathlib import Path
sys.path.insert(0, %r); import tvpair
print("PIN?", flush=True)
if sys.stdin.readline().strip() != "4711":
    print("AssertionError: verify_server_proof", flush=True); sys.exit(1)
d = Path(os.environ["XDG_DATA_HOME"]) / "pymobiledevice3"; d.mkdir(exist_ok=True)
r = d / ("remote_" + sys.argv[1] + ".plist"); r.write_bytes(plistlib.dumps({"private_key": b"k", "addr": sys.argv[2] + ":" + sys.argv[3]}))
tvpair.keep_host_identifier(r, "HOST-AT-PAIRING"); print("PAIRED", flush=True)""" % str(Path(T.__file__).resolve().parent)
T.child_cmd = lambda i, a, p: [sys.executable, "-c", P_FAKE, i, a, str(p)]
T.find_pairable = lambda timeout=3.0: [{"name": "r/office/tv", "identifier": "PAIR-ID-1", "address": "192.168.0.20", "port": 49153}]
for u in ("/admin/apple-tvs/pair/find.json", "/admin/apple-tvs/pair/state.json"):
    assert xf.get(u).status_code == 403
assert xf.post("/admin/apple-tvs/pair/start", data={"csrf": fcsrf, "identifier": "PAIR-ID-1"}).status_code == 403
assert xf.get("/admin/apple-tvs/pair").status_code == 302
# F45: Settings > Apple TV has the admin's Pair Apple TV row, which opens the Pair page; a friend's has none (checked above)
h = xboss.get("/apple-tv").data.decode(); assert "Register Apple TV" in h and "Pair Apple TV</div>\n<span class=val>0 paired<" in h
assert '<a class="row mrow" href=/admin/apple-tvs/pair data-push>' in h[h.index("id=tvPair"):] and h.index("id=tvPair") < h.index("<form")
h = xboss.get("/admin/apple-tvs/pair").data.decode(); assert "Remote App and Devices" in h and "No Apple TVs paired yet." in h
# B35: the PIN form and the message box are .c (display:flex), which outranks the hidden attribute without a .c[hidden] rule
assert '<form class="c mg" data-pin hidden>' in h and "<p class=c data-msg hidden>" in h and ".c[hidden]{display:none}" in h
assert h.index(".c{padding") < h.index(".c[hidden]{display:none}")  # after .c, so it wins at equal source order too
assert xboss.get("/admin/apple-tvs/pair/state.json").get_json()["state"] == "none"
r = xboss.post("/admin/apple-tvs/pair/start", data={"csrf": xcsrf, "identifier": "PAIR-ID-1"}).get_json()
assert r["state"] == "failed" and "last Find" in r["error"]  # only what Find found can be paired
assert xboss.post("/admin/apple-tvs/pair/start", data={"csrf": "nope", "identifier": "PAIR-ID-1"}).status_code == 403
assert xboss.get("/admin/apple-tvs/pair/find.json").get_json() == {"tvs": [{"name": "r/office/tv", "identifier": "PAIR-ID-1", "address": "192.168.0.20"}], "error": None}
def p_wait(want):
    end = time.time() + 20
    while (s := xboss.get("/admin/apple-tvs/pair/state.json").get_json())["state"] != want and time.time() < end:
        time.sleep(0.05)
    assert s["state"] == want, s
    return s
assert xboss.post("/admin/apple-tvs/pair/start", data={"csrf": xcsrf, "identifier": "PAIR-ID-1"}).get_json()["name"] == "r/office/tv"
p_wait("pin")
assert xboss.post("/admin/apple-tvs/pair/pin", data={"csrf": xcsrf, "pin": "12a"}).get_json()["state"] == "pin"  # not a PIN: asked again
xboss.post("/admin/apple-tvs/pair/pin", data={"csrf": xcsrf, "pin": "9999"})
assert "didn't take that PIN" in p_wait("failed")["error"] and not (X.DATA / "tv-paired.json").exists()
xboss.post("/admin/apple-tvs/pair/start", data={"csrf": xcsrf, "identifier": "PAIR-ID-1"}); p_wait("pin")
assert xboss.post("/admin/apple-tvs/pair/pin", data={"csrf": xcsrf, "pin": " 4711 "}).get_json()["state"] in ("pairing", "registering", "paired")  # T3: the fake prints PAIRED at once, so the reader can be past pairing
assert p_wait("paired")["name"] == "r/office/tv"
p_rec = X.DATA / "pymobiledevice3" / "remote_PAIR-ID-1.plist"  # the record is in the data folder
assert plistlib.loads(p_rec.read_bytes()) == {"private_key": b"k", "addr": "192.168.0.20:49153", "host_identifier": "HOST-AT-PAIRING"}
# B33: the host id the TV paired with stays in the record, so a new container hostname still passes pair-verify; one already there wins
assert T.keep_host_identifier(p_rec, "OTHER-HOST") == "HOST-AT-PAIRING" and plistlib.loads(p_rec.read_bytes())["host_identifier"] == "HOST-AT-PAIRING"
assert not p_rec.with_suffix(".tmp").exists()
assert [t["name"] for t in T.paired(X.DATA)] == ["r/office/tv"]
h = xboss.get("/admin/apple-tvs/pair").data.decode(); assert "r/office/tv" in h and "No Apple TVs paired" not in h
# B36: a Paired row is a plain two-line row (name, short status): no address as a .val, no kvr (it held the name to one long line)
assert "192.168.0.20" not in h and 'class="g tvpl"><div class=row><div>r/office/tv<small>' in h and "kvr" not in h.split("<h3 class=hdr>Paired")[1].split("tvManage")[0]
assert "Pair Apple TV</div>\n<span class=val>1 paired<" in xboss.get("/apple-tv").data.decode()
T.child_cmd = lambda i, a, p: [sys.executable, "-c", "import time; print('PIN?', flush=True); time.sleep(60)"]
p_slow = T.start(X.DATA, T.find_pairable()[0]); p_wait("pin"); p_slow.at -= T.PAIR_TIMEOUT + 1  # no PIN in time: given up
p_err = p_wait("failed")["error"]; assert "No PIN came" in p_err and p_slow.proc.wait(10) is not None, p_err
T.child_cmd = lambda i, a, p: [sys.executable, "-c", "import sys, time; print('PIN?', flush=True); sys.stdin.readline(); time.sleep(60)"]
p_slow = T.start(X.DATA, T.find_pairable()[0]); p_wait("pin"); assert T.send_pin("4711") and T.state()["state"] == "pairing"
p_slow.at -= T.PAIR_TIMEOUT + 1  # the TV never finishes after the PIN: stopped too, whether or not the page asks
end = time.time() + 20
while p_slow.proc.poll() is None and time.time() < end: time.sleep(0.05)
assert p_slow.proc.poll() is not None and "didn't finish pairing" in p_wait("failed")["error"]
assert "else if(!live)return" in xboss.get("/admin/apple-tvs/pair").data.decode()  # a pairing that ended before isn't shown again (no reload loop)
T.find_pairable = lambda timeout=3.0: (_ for _ in ()).throw(OSError("Network is unreachable"))
assert "couldn't look for Apple TVs" in xboss.get("/admin/apple-tvs/pair/find.json").get_json()["error"]
# F47: a pairing also registers the Apple TV with Apple by the UDID the child read over the new pairing (UDID <udid>), once:
# pairing it again asks Apple nothing. A child that couldn't read it (NOUDID) still pairs, and the page says it isn't registered.
TV_P, p_before = "00008110-0022446688AACCEE", T.paired_file(X.DATA).read_text()
x_real[TV_P], X.asc, x_calls[:], X.SLOTS = "APPLE_TV", x_asc, [], 200  # the 100 slots were filled above
p_udid = lambda out: [sys.executable, "-c", "print('PIN?', flush=True); input(); print('PAIRED', flush=True); print(%r, flush=True)" % out]
p_tv = {"name": "Den TV", "identifier": "PAIR-ID-2", "address": "192.168.0.21", "port": 49154}
T.child_cmd = lambda i, a, p: p_udid("NOUDID LookupError: the Apple TV isn't on _remotepairing._tcp")
T.start(X.DATA, p_tv); p_wait("pin"); T.send_pin("4711")
s = p_wait("paired"); assert s["reg"]["state"] == "failed" and "couldn't read its UDID" in s["reg"]["words"] and not x_calls, s
h = xboss.get("/admin/apple-tvs/pair").data.decode(); assert "Den TV<small>The server couldn&#39;t read its UDID" in h, h[-3000:]
assert "if(r.state!=\"failed\")setTimeout" in h  # Apple's error stays on the page, no reload
T.child_cmd = lambda i, a, p: p_udid("UDID " + TV_P.lower())
x_signs[:] = []
T.start(X.DATA, p_tv); p_wait("pin"); T.send_pin("4711")
s = p_wait("paired"); assert s["reg"] == {"state": "registered", "words": X.PAIR_REG["registered"]}, s
assert [c for c in x_calls if c[0] == "POST"] == [("POST", "/devices", {"json": {"data": {"type": "devices", "attributes": {
    "name": "Den TV", "udid": TV_P, "platform": "IOS"}}}})] and TV_P in X.tv_profile_udids() and x_signs == [1]
assert next(t for t in T.paired(X.DATA) if t["identifier"] == "PAIR-ID-2")["udid"] == TV_P.lower()
assert "Den TV<small>Registered</small>" in xboss.get("/admin/apple-tvs/pair").data.decode()
x_calls[:] = []
T.start(X.DATA, p_tv); p_wait("pin"); T.send_pin("4711")  # paired again: already registered, so Apple isn't asked
s = p_wait("paired"); assert s["reg"] == {"state": "registered", "words": X.PAIR_REG["already"]} and x_calls == [] and x_signs == [1], s
T.child_cmd = lambda i, a, p: p_udid("NOUDID TimeoutError")  # the UDID kept from the first pairing still counts
T.start(X.DATA, p_tv); p_wait("pin"); T.send_pin("4711")
assert p_wait("paired")["reg"]["words"] == X.PAIR_REG["already"] and x_calls == []
x_new[0] = "PROCESSING"; x_real["d" * 40] = "APPLE_TV"  # Apple still adding it
T.child_cmd = lambda i, a, p: p_udid("UDID " + "D" * 40)
T.start(X.DATA, dict(p_tv, identifier="PAIR-ID-3", name="Loft TV")); p_wait("pin"); T.send_pin("4711")
assert p_wait("paired")["reg"]["state"] == "waiting" and "d" * 40 in X.load_json(X.TV_WAITING)
assert "Loft TV<small>Apple is still adding it</small>" in xboss.get("/admin/apple-tvs/pair").data.decode()
x_new[0] = "ENABLED"
X.asc = lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("App Store Connect POST /devices: 409"))
T.child_cmd = lambda i, a, p: p_udid("UDID " + "e" * 40)
T.start(X.DATA, dict(p_tv, identifier="PAIR-ID-4", name="Attic TV")); p_wait("pin"); T.send_pin("4711")
s = p_wait("paired"); assert s["reg"]["state"] == "failed" and "409" in s["reg"]["words"], s
X.asc = x_asc
assert T.udid_from(["PAIRED", "found at x", "UDID abc"]) == "abc" and T.udid_from(["PAIRED", "NOUDID x"]) is None
X.SLOTS = 100; T.paired_file(X.DATA).write_text(p_before)  # F44b below installs on r/office/tv, the one paired Apple TV
assert "COPY app.py tvpair.py" in Path("Dockerfile").read_text() and "network_mode: host" in Path("compose.yaml").read_text()
# F44b: INSTALL on the Apps tab's Apple TV section, per app and per Apple TV paired with the server (r/office/tv, paired above).
# The TV is found on _remotepairing._tcp and its record matched by authTag; the install child is a fake that prints its steps.
I = X.tvinstall
from pymobiledevice3.remote.siphash import compute_auth_tag
import base64
i_irk, i_other = bytes(range(16)), bytes(range(16, 32))
i_tag = lambda irk, ident: base64.b64encode(compute_auth_tag(irk, ident)).decode()
R_INST, R_HOST = "Office TV._remotepairing._tcp.local", "Office-TV.local"
r_txt = b"".join(bytes([len(s)]) + s for s in (b"identifier=ADV-ID-9", b"authTag=" + i_tag(i_irk, "ADV-ID-9").encode(), b"ver=24"))
r_ans = struct.pack(">HHHHHH", 8, 0x8400, 0, 1, 0, 4) + p_rr(I.SERVICE, T.PTR, p_name(R_INST)) + \
    p_rr(R_INST, T.SRV, struct.pack(">HHH", 0, 0, 49152) + p_name(R_HOST)) + p_rr(R_INST, T.TXT, r_txt) + p_rr(R_HOST, T.A, bytes([192, 168, 0, 20]))
i_found = I.answers(T.dns_records(r_ans))
assert i_found == [{"identifier": "ADV-ID-9", "authTag": i_tag(i_irk, "ADV-ID-9"), "address": "192.168.0.20", "port": 49152}], i_found
assert I.answers(p_recs) == [] and T.missing_questions(T.dns_records(r_ans)[:1], I.SERVICE) == [(R_INST, T.SRV), (R_INST, T.TXT)]
assert I.match(i_found, i_irk) == i_found[0] and I.match(i_found, i_other) is None  # the record is matched by authTag, not identifier
with zipfile.ZipFile(X.SIGNED / "Sofa.ipa", "w") as z:  # a second Apple TV app (F43's Sofa was deleted above)
    z.writestr("Payload/Sofa.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": "com.me.sofa", "CFBundleDisplayName": "Sofa",
        "CFBundleShortVersionString": "1.0", "DTPlatformName": "appletvos"}))
h = xboss.get("/").data.decode(); tv_at = h.index("id=t-appletv")  # F48: the INSTALL rows are on the admin's Apple TV tab
assert "id=tvapps" not in h and h.index("id=tvadd") < h.index("id=tvi") < h.index("id=tvPairTab") and tv_at < h.index("id=tvi")
assert "<div>Pair Apple TV</div>\n<span class=val>1 paired</span>" in h and "INSTALL</button>" not in h[:tv_at]
assert 'id=tvi data-csrf="' in h and 'aria-label="Install Couch Game on r/office/tv"' in h and 'aria-label="Install Sofa on r/office/tv"' in h, h[tv_at:tv_at + 2500]
assert 'data-app="Couch Game" data-tv="PAIR-ID-1"' in h and "DOWNLOAD IPA" in h[tv_at:] and "like a friend's\nin another house" in h and "Pair an Apple TV with the server" not in h
for cl in (xf, xg, xn):  # friends: Download IPA only, never the server's Apple TVs
    assert "data-go" not in (fh := cl.get("/").data.decode()) and cl.get("/tv-install/state.json").status_code == 403
    assert "id=t-appletv" not in fh and "href=#appletv" not in fh  # F48: no Apple TV tab
assert xg.post("/tv-install", data={"csrf": gcsrf, "app": "Sofa", "tv": "PAIR-ID-1"}).status_code == 403
assert xboss.post("/tv-install", data={"csrf": "nope", "app": "Sofa", "tv": "PAIR-ID-1"}).status_code == 403
for bad in ({"app": "PhoneApp", "tv": "PAIR-ID-1"}, {"app": "Sofa", "tv": "NOT-PAIRED"}, {"app": "../signed/Sofa", "tv": "PAIR-ID-1"}):
    r = xboss.post("/tv-install", data={"csrf": xcsrf, **bad}); assert r.status_code == 404 and "Reload the page" in r.get_json()["error"], bad
I_FAKE = """import os, sys, time
from pathlib import Path
print("STEP finding", flush=True)
if not (Path(os.environ["XDG_DATA_HOME"]) / "pymobiledevice3" / ("remote_" + sys.argv[1] + ".plist")).exists():
    print("NORECORD", flush=True); sys.exit(2)
if open(sys.argv[2], "rb").read(2) != b"PK": print("NOTFOUND", flush=True); sys.exit(2)
print("found at 192.168.0.20:49152", flush=True); print("STEP connecting", flush=True); print("STEP sending", flush=True)
for p in (5, 40, 90): print("PROGRESS", p, flush=True); time.sleep(float(os.environ.get("I_SLOW", "0")))
print("INSTALLED", flush=True)"""
i_cmds = []
I.child_cmd = lambda ident, ipa: i_cmds.append((ident, Path(ipa).name)) or [sys.executable, "-c", I_FAKE, ident, str(ipa)]
def i_wait(want, tv="PAIR-ID-1"):
    end = time.time() + 20
    while (s := xboss.get("/tv-install/state.json").get_json()["installs"].get(tv, {})).get("state") != want and time.time() < end:
        time.sleep(0.05)
    assert s.get("state") == want, s
    return s
r = xboss.post("/tv-install", data={"csrf": xcsrf, "app": "Sofa", "tv": "PAIR-ID-1"}).get_json()
assert r["error"] is None and r["installs"]["PAIR-ID-1"]["app"] == "Sofa" and i_cmds == [("PAIR-ID-1", "Sofa.ipa")]
assert i_wait("installed") == {"app": "Sofa", "tv": "r/office/tv", "state": "installed", "percent": 100, "error": None}
os.environ["I_SLOW"] = "0.3"  # one install per Apple TV at a time: a second tap while one runs starts nothing
xboss.post("/tv-install", data={"csrf": xcsrf, "app": "Couch Game", "tv": "PAIR-ID-1"}); i_wait("installing")
r = xboss.post("/tv-install", data={"csrf": xcsrf, "app": "Sofa", "tv": "PAIR-ID-1"}).get_json()
assert r["installs"]["PAIR-ID-1"]["app"] == "Couch Game" and len(i_cmds) == 3 - 1
assert i_wait("installed")["app"] == "Couch Game"; del os.environ["I_SLOW"]
(X.DATA / "pymobiledevice3" / "remote_PAIR-ID-1.plist").rename(X.DATA / "pymobiledevice3" / "gone.plist")
xboss.post("/tv-install", data={"csrf": xcsrf, "app": "Sofa", "tv": "PAIR-ID-1"})
assert "no pairing record for r/office/tv" in i_wait("failed")["error"]
(X.DATA / "pymobiledevice3" / "gone.plist").rename(X.DATA / "pymobiledevice3" / "remote_PAIR-ID-1.plist")
assert "didn't find r/office/tv on the network" in I.failure(["STEP finding", "NOTFOUND"], "r/office/tv")
assert "Pair it again" in I.failure(["pymobiledevice3.exceptions.ConnectionTerminatedError: Connection was terminated abruptly."], "t")
assert "refused the app's signature" in I.failure(["AppInstallError: ApplicationVerificationFailed"], "r/office/tv")
assert I.failure(["Traceback (most recent call last):", "File x", "pymobiledevice3.exceptions.AppInstallError: "
                  "MismatchedApplicationIdentifierEntitlement: Upgrade's application-identifier entitlement string "
                  "(ABCDE12345.com.google.ios.youtube) does not match installed application's application-identifier "
                  "string (EQHXZ8M8AV.com.google.ios.youtube); rejecting upgr"], "r/office/tv", "YouTube") == \
    "r/office/tv already has YouTube from the App Store or another signer. Delete it on the Apple TV, then INSTALL again."
assert I.failure(["Traceback (most recent call last):", "File x", "RuntimeError: boom"], "t") =="The install didn't finish. (RuntimeError: boom)"
I.child_cmd = lambda ident, ipa: [sys.executable, "-c", "import time; print('STEP finding', flush=True); time.sleep(60)"]
i_slow = I.start(X.DATA, T.paired(X.DATA)[0], "Sofa", X.SIGNED / "Sofa.ipa"); i_wait("finding"); i_slow.at -= I.INSTALL_TIMEOUT + 1
assert "didn't answer for 30 minutes" in i_wait("failed")["error"] and i_slow.proc.wait(10) is not None  # a silent child is stopped
# B34: an Apple TV paired before F47 has no udid in tv-paired.json: the Paired list makes no false 'Not registered with Apple'.
# It says how to check; INSTALL then keeps the UDID and the list says Registered.
b_reg = next(d["attributes"] for d in X.tv_rows(X.cached_devices()[0]) if X.clean_udid(d["attributes"]["udid"]) in X.tv_profile_udids())
b_old = json.loads(T.paired_file(X.DATA).read_text())  # r/office/tv as a pairing made before F47 wrote it: no udid, no reg
b_old["PAIR-ID-1"] = {k: v for k, v in b_old["PAIR-ID-1"].items() if k not in ("udid", "reg")}
T.paired_file(X.DATA).write_text(json.dumps(b_old)); assert T.paired(X.DATA)[0]["name"] == "r/office/tv"
h = xboss.get("/admin/apple-tvs/pair").data.decode()
assert "r/office/tv<small>" + X.PAIRED_UNCHECKED + "</small>" in h and "Not registered with Apple" not in h, h[-3000:]
assert X.PAIRED_UNCHECKED == "Not checked with Apple" and X.PAIRED_UNCHECKED_HOW in h  # B36: short status; the how-to is the footer
I.child_cmd = lambda ident, ipa: [sys.executable, "-c", I_FAKE.replace('print("STEP sending"', 'print("UDID ' + b_reg["udid"] + '", flush=True); print("STEP sending"'), ident, str(ipa)]
xboss.post("/tv-install", data={"csrf": xcsrf, "app": "Sofa", "tv": "PAIR-ID-1"}); i_wait("installed")
assert next(t for t in T.paired(X.DATA) if t["identifier"] == "PAIR-ID-1")["udid"] == b_reg["udid"]
h = xboss.get("/admin/apple-tvs/pair").data.decode()
assert "r/office/tv<small>Registered</small>" in h and X.PAIRED_UNCHECKED_HOW not in h  # B36: the how-to only while one is unchecked
assert not T.learn_udid(X.DATA, "NOT-PAIRED", "x") and not T.learn_udid(X.DATA, "PAIR-ID-1", b_reg["udid"])  # unknown or unchanged
assert "COPY app.py tvpair.py tvinstall.py" in Path("Dockerfile").read_text()
assert "${PORT}" in Path("Dockerfile").read_text() and "pymobiledevice3==" in Path("requirements.txt").read_text()
print("ok")
