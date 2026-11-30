"""B38: the Files tab with its DOWNLOAD buttons, in headless Chromium on docs/readme_shots.py's demo data (plus a second file).

    uv run -q --no-project --with-requirements requirements.txt --with playwright --with pillow python \
        journal/2026-11-30-B38-downloads-in-safari/files_shot.py OUT.png
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1]).resolve()
src = (ROOT / "docs" / "readme_shots.py").read_text()
sys.argv = [sys.argv[0], "--plain"]
g = {"__file__": str(ROOT / "docs" / "readme_shots.py"), "__name__": "shots"}
exec(compile(src[:src.index('raw = tmp / "raw"')], "readme_shots.py", "exec"), g)
A = g["A"]
(A.FILES / "notes v2.txt").write_text("hello friends\n" * 2000)
srv, BASE = g["serve"]()
from PIL import Image
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser, pg = g["browse"](p)
    pg.goto(f"{BASE}/?password=demo-admin-pass")
    pg.goto(f"{BASE}/?enrolled={A.device_token(g['UDID'])}")
    pg.goto(BASE + "/#files")
    pg.reload()
    pg.wait_for_timeout(800)
    pg.screenshot(path=str(out))
    Image.open(out).resize((402, 874)).save(out, optimize=True)
    print(pg.evaluate("[...document.querySelectorAll('#t-files a.xdl')].map(a=>[a.textContent,a.target,a.hasAttribute('download')])"))
    browser.close()
srv.shutdown()
