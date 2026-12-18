"""B45 repro: render the setup steps from the app at the given path, open them at 390 wide, tap 'I turned it off', report where step 2 sits."""
import os, sys, tempfile, threading
from pathlib import Path
repo = Path(sys.argv[1]); sys.path.insert(0, str(repo))
tmp = Path(tempfile.mkdtemp())
os.environ.update(DATA=str(tmp), PASSWORD="hunter2-but-longer", PUBLIC_URL="https://x.test", SECRET_KEY="k" * 32,
                  BUNDLE_ID="com.me.*", ADMIN_PASSWORD="admin-pass-also-long")
threading.Thread.start = lambda self: None
os.chdir(repo)
import plistlib, zipfile
(tmp / "apps").mkdir()
for i in range(10):  # a real server lists several apps under the setup steps
    with zipfile.ZipFile(tmp / "apps" / f"App{i}.ipa", "w") as z:
        z.writestr(f"Payload/App{i}.app/Info.plist", plistlib.dumps({"CFBundleIdentifier": f"com.me.app{i}", "CFBundleVersion": "1",
                   "CFBundleShortVersionString": "1.0", "CFBundleName": f"App {i}"}, fmt=plistlib.FMT_BINARY))
import app as A
A.SIGNED.mkdir(parents=True, exist_ok=True)
import shutil
for i in range(10): shutil.copy(tmp / "apps" / f"App{i}.ipa", A.SIGNED / f"App{i}.ipa")
A.resign = lambda *a, **k: None
c = A.app.test_client()
r = c.get("/?password=hunter2-but-longer", follow_redirects=True)
html = r.data.decode()
assert "id=sdp open" in html, "setup steps not unfolded"
html = html.replace('"/static/', f'"file://{repo}/static/').replace("=/static/", f"=file://{repo}/static/")
out = tmp / "page.html"; out.write_text(html)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    print("launching", flush=True)
    b = p.chromium.launch(executable_path="/usr/bin/chromium", timeout=30000)
    pg = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    pg.set_default_timeout(15000)
    pg.route("http*://**", lambda route: route.abort())
    print("loading", flush=True)
    pg.goto(out.as_uri(), wait_until="domcontentloaded"); pg.wait_for_timeout(500)
    pg.evaluate("localStorage.clear()")
    btn = pg.get_by_text("I turned it off")
    btn.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
    print("before tap: #scr.scrollTop", pg.evaluate("scr.scrollTop"), "#reg top", pg.evaluate("reg.getBoundingClientRect().top"))
    btn.tap(); pg.wait_for_timeout(1500)
    top = pg.evaluate("reg.getBoundingClientRect().top")
    print("after tap: #scr.scrollTop", pg.evaluate("scr.scrollTop"), "#reg top", top, "max", pg.evaluate("scr.scrollHeight-scr.clientHeight"))
    print("STEP 2 AT TOP" if 40 <= top <= 80 else "STEP 2 NOT AT TOP", flush=True)
    try: pg.screenshot(path=sys.argv[2], timeout=10000, animations="disabled")
    except Exception as e: print("no screenshot:", e)
    print("STEP 2 AT TOP" if 40 <= top <= 80 else "STEP 2 NOT AT TOP")
    b.close()
