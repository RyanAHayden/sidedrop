"""F37 spike helper: one App Store Connect API call, printed as JSON.

    uv run -q --no-project --with 'pyjwt[crypto]' --with requests python asc.py GET /devices 'filter[platform]=IOS'
    uv run ... python asc.py POST /profiles @body.json

Reads the key from ~/sync/default/signing/other/ (asc.p8, key ID PFAXKX35NV, asc-issuer.txt). No secrets in this file."""
import json
import sys
import time
from pathlib import Path

import jwt
import requests

KEYS = Path.home() / "sync/default/signing/other"
KEY_ID = "PFAXKX35NV"


def asc(method, path, params=None, body=None):
    now = int(time.time())
    token = jwt.encode({"iss": (KEYS / "asc-issuer.txt").read_text().strip(), "iat": now, "exp": now + 600,
                        "aud": "appstoreconnect-v1"}, (KEYS / "asc.p8").read_text(), algorithm="ES256",
                       headers={"kid": KEY_ID})
    r = requests.request(method, f"https://api.appstoreconnect.apple.com/v1{path}", params=params, json=body,
                         headers={"Authorization": f"Bearer {token}"}, timeout=30)
    return r.status_code, (r.json() if r.content else {})


if __name__ == "__main__":
    method, path, *rest = sys.argv[1:]
    params, body = {}, None
    for a in rest:
        if a.startswith("@"):
            body = json.loads(Path(a[1:]).read_text())
        else:
            k, _, v = a.partition("=")
            params[k] = v
    code, out = asc(method, path, params or None, body)
    print(code)
    print(json.dumps(out, indent=1))
