"""B38 phone check: serve the real app on the LAN with one shared file (a .txt and a .pdf, which Safari would preview) and print
their signed /f/ links, so the iPhone 7 (ssh 7) can open them in Safari: `uiopen <link>`, then `phonectl shot`.

    uv run -q --no-project --with-requirements requirements.txt python journal/2026-11-30-B38-downloads-in-safari/phone_server.py LAN_IP PORT SECONDS
"""
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

ip, port, secs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ROOT = Path(__file__).resolve().parents[2]
tmp = Path(tempfile.mkdtemp(prefix="sidedrop-b38-"))
os.environ.update(DATA=str(tmp), PUBLIC_URL=f"http://{ip}:{port}", PASSWORD="b38-friends", ADMIN_PASSWORD="b38-admin", SECRET_KEY="b" * 32)
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
start, threading.Thread.start = threading.Thread.start, lambda self: None  # no background source sync at import
import app as A
threading.Thread.start, A.SOURCES = start, []
A.FILES.mkdir(parents=True, exist_ok=True)
(A.FILES / "notes.txt").write_text("hello from SideDrop B38\n" * 50)
(A.FILES / "guide.pdf").write_bytes(b"%PDF-1.1\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")
with A.app.test_request_context():
    for n in ("notes.txt", "guide.pdf"):
        print(A.signed_url(f"/f/{n}"), flush=True)
from werkzeug.serving import make_server
srv = make_server("0.0.0.0", port, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(secs)
srv.shutdown()
shutil.rmtree(tmp, True)
