"""B37 check: the page's theme-color in a Safari tab and in the Home Screen app (navigator.standalone as iOS sets it, and
Chromium's display-mode: standalone through CDP), on docs/readme_shots.py's demo data.

    uv run -q --no-project --with-requirements requirements.txt --with playwright --with pillow python \
        journal/2026-11-30-B37-standalone-black-status-bar/check.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
src = (ROOT / "docs" / "readme_shots.py").read_text()
sys.argv = [sys.argv[0], "--plain"]
g = {"__file__": str(ROOT / "docs" / "readme_shots.py"), "__name__": "shots"}
exec(compile(src[:src.index('raw = tmp / "raw"')], "readme_shots.py", "exec"), g)
A = g["A"]
srv, BASE = g["serve"]()
from playwright.sync_api import sync_playwright

META = "document.querySelector('meta[name=theme-color]').content"
with sync_playwright() as p:
    browser, pg = g["browse"](p)
    pg.goto(f"{BASE}/?password=demo-admin-pass")
    pg.goto(f"{BASE}/?enrolled={A.device_token(g['UDID'])}")
    for tone, n in (("light", "classic"), ("light", "sepia"), ("dark", "nord")):
        pg.evaluate(f"localStorage.mode='{tone}';localStorage['{tone}Theme']='{n}'")
        pg.reload()
        print("tab", n, pg.evaluate(META))
    ctx = pg.context
    nav = ctx.new_page()
    nav.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true})")
    nav.goto(BASE + "/")
    print("navigator.standalone, sepia:", nav.evaluate(META))
    mq = ctx.new_page()
    cdp = ctx.new_cdp_session(mq)
    cdp.send("Emulation.setEmulatedMedia", {"features": [{"name": "display-mode", "value": "standalone"}]})
    mq.goto(BASE + "/")
    print("display-mode standalone matches:", mq.evaluate("matchMedia('(display-mode: standalone)').matches"), "meta:", mq.evaluate(META))
    browser.close()
srv.shutdown()
