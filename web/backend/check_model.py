"""MUFSAL - why is the AI analysis not working?

Run it from the backend folder:      python check_model.py
Optionally give it an X-ray to send:  python check_model.py uploads/xrays/<file>.png

ai_analysis.py catches every error and only writes it to the log, so a failure is silent and
the case is simply created without a result. This script walks the same path step by step and
prints what actually went wrong. It writes nothing to the database.
"""
import base64
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
load_dotenv(HERE / ".env")

OK, BAD, WARN = "[ ok ]", "[FAIL]", "[warn]"


def head(n, title):
    print(f"\n--- {n}. {title} " + "-" * max(0, 56 - len(title)))


# ------------------------------------------------------------------ 1. the settings
head(1, "settings in .env")
url = os.environ.get("MODEL_API_URL", "").rstrip("/")
key = os.environ.get("MODEL_API_KEY", "")
print(f"  MODEL_API_URL  {url or '(not set)'}")
print(f"  MODEL_API_KEY  {'set, ' + str(len(key)) + ' characters' if key else '(not set)'}")
if not url:
    print(f"{BAD} MODEL_API_URL is missing, so model_service.predict() raises before it sends anything.")
    sys.exit(1)
if not key:
    print(f"{WARN} MODEL_API_KEY is empty. If the Space checks the key, it will answer 401 or 403.")
scheme = url.split("://", 1)[0] if "://" in url else "https"
host = url.split("//", 1)[-1].split("/")[0]
if ":" in host:
    host, port = host.rsplit(":", 1)
    port = int(port)
else:
    port = 443 if scheme == "https" else 80

# ------------------------------------------------------------------ 2. can we reach the host
head(2, f"reaching {host}")
try:
    ip = socket.gethostbyname(host)
    print(f"{OK} DNS -> {ip}")
except Exception as e:
    print(f"{BAD} DNS failed: {e}\n       No internet, or the address in .env is wrong.")
    sys.exit(1)
sys.path.insert(0, str(HERE))
from model_service import _tls_context          # noqa: E402  the same settings the real call uses


def _tls_try(ctx):
    with socket.create_connection((host, port), timeout=20) as s:
        if scheme == "https":
            ctx.wrap_socket(s, server_hostname=host)


try:
    t = time.time()
    _tls_try(ssl.create_default_context())
    print(f"{OK} connected on port {port} in {time.time() - t:.1f}s (python's default strictness)")
except ssl.SSLCertVerificationError as e:
    print(f"{WARN} python's default verification refused the certificate: {e.verify_message or e}")
    try:
        _tls_try(_tls_context())
        print(f"{OK} but it passes with the settings model_service.py uses (VERIFY_X509_STRICT off).")
        print("       So the app works, and something on this machine or network is still")
        print("       re-signing the traffic - run check_tls.py to see what.")
    except Exception as e2:
        print(f"{BAD} it is refused that way too: {e2}")
        print("       Run check_tls.py: this is not the strictness flag, it is the certificate itself.")
        sys.exit(1)
except Exception as e:
    print(f"{BAD} cannot connect on port {port}: {e}")
    sys.exit(1)

# ------------------------------------------------------------------ 3. is the Space awake
head(3, "is the Space awake")
try:
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(url + "/"), timeout=120, context=_tls_context()) as a:
        body = a.read(400).decode("utf-8", "replace")
    print(f"{OK} GET / -> {a.status} in {time.time() - t:.1f}s")
    low = body.lower()
    for word in ("sleeping", "building", "paused", "starting", "runtime error", "no application file"):
        if word in low:
            print(f"{WARN} the page says '{word}'. The Space is not serving yet.")
except urllib.error.HTTPError as e:
    print(f"{WARN} GET / -> {e.code} {e.reason} (some Spaces answer only on /predict, so this may be fine)")
except Exception as e:
    print(f"{BAD} GET / failed: {type(e).__name__}: {e}")
    print("       A sleeping Space can take a minute or two. Open the address in your browser,")
    print("       wait until the page loads, then run this script again.")

# ------------------------------------------------------------------ 4. the real call
head(4, "POST /predict - the call ai_analysis makes")
if len(sys.argv) > 1:
    img = Path(sys.argv[1])
else:
    found = sorted((HERE / "uploads").rglob("*.png")) + sorted((HERE / "uploads").rglob("*.jpg"))
    found = [p for p in found if "gradcam" not in str(p).lower()]
    img = found[0] if found else None
if img is None or not img.exists():
    print(f"{BAD} no X-ray found to send. Give one: python check_model.py <path to an image>")
    sys.exit(1)
data = img.read_bytes()
print(f"  sending {img.name} ({len(data):,} bytes)")

req = urllib.request.Request(
    url + "/predict", data=data, method="POST",
    headers={"Content-Type": "application/octet-stream", "X-Api-Key": key})
try:
    t = time.time()
    with urllib.request.urlopen(req, timeout=180, context=_tls_context()) as a:
        raw = a.read()
    print(f"{OK} answered {a.status} in {time.time() - t:.1f}s, {len(raw):,} bytes")
except urllib.error.HTTPError as e:
    import re
    detail = e.read()[:2000].decode("utf-8", "replace")
    detail = re.sub(r"<[^>]+>", " ", detail)          # an error page is usually HTML; keep the words only
    detail = " ".join(detail.split())[:180] or "(no message)"
    print(f"{BAD} HTTP {e.code} {e.reason} after {time.time() - t:.1f}s")
    print(f"       the Space answered: {detail}")
    print({401: "       401/403 means the key in .env and the key saved in the Space are not the same.",
           403: "       401/403 means the key in .env and the key saved in the Space are not the same.",
           404: "       404 means the address is wrong, or the Space was renamed or made private.",
           503: "       503 means the Space is asleep or restarting. Open it in the browser, then retry."}
          .get(e.code, "       a 5xx is the model itself failing inside the Space - look at its logs."))
    sys.exit(1)
except Exception as e:
    print(f"{BAD} {type(e).__name__}: {e} after {time.time() - t:.1f}s")
    print("       A timeout here is the usual sign of a sleeping Space: TIMEOUT in model_service.py")
    print("       is 180 seconds and a cold start can take longer. Wake it in the browser and retry.")
    sys.exit(1)

# ------------------------------------------------------------------ 5. the answer
head(5, "is the answer the shape ai_analysis expects")
try:
    r = json.loads(raw)
except Exception as e:
    print(f"{BAD} the answer is not JSON: {e}\n       first bytes: {raw[:200]!r}")
    sys.exit(1)
print(f"  keys: {sorted(r)}")
problems = []
for field in ("grade", "confidence", "probs", "gradcam_png"):
    if field not in r:
        problems.append(f"missing '{field}'")
if problems:
    print(f"{BAD} " + "; ".join(problems))
    sys.exit(1)
print(f"{OK} grade={r['grade']}  confidence={r['confidence']}  probs={r['probs']}")

# ------------------------------------------------------------------ 6. would the database accept it
head(6, "would the database accept this result")
sys.path.insert(0, str(HERE))
from priority import compute_priority          # noqa: E402

grade, conf = r["grade"], round(float(r["confidence"]), 3)
probs = [round(float(p), 3) for p in r["probs"]]
pr = compute_priority(r["grade"], r["confidence"])
checks = [
    ("ai_grade_valid        grade 0..4", isinstance(grade, int) and 0 <= grade <= 4, grade),
    ("ai_confidence_valid   0..1", 0 <= conf <= 1, conf),
    ("ai_probabilities_valid 0..1", len(probs) == 5 and all(0 <= p <= 1 for p in probs), probs),
    ("ai_priority_valid     low/medium/high", pr in ("low", "medium", "high"), pr),
]
for name, good, value in checks:
    print(f"  {OK if good else BAD} {name:<36} {value}")
if not all(c[1] for c in checks):
    print(f"{BAD} the Space answers, but the database CHECK constraints would refuse the row.")
    print("       That failure also happens inside ai_analysis and is also swallowed.")
    sys.exit(1)

# ------------------------------------------------------------------ 7. can the heat map be written
head(7, "writing the Grad-CAM image")
try:
    png = base64.b64decode(r["gradcam_png"])
    d = HERE / "uploads" / "gradcam"
    d.mkdir(parents=True, exist_ok=True)
    test = d / "_check_model_test.png"
    test.write_bytes(png)
    size = test.stat().st_size
    test.unlink()
    print(f"{OK} decoded and wrote {size:,} bytes to {d}")
except Exception as e:
    print(f"{BAD} {type(e).__name__}: {e}\n       the call works but the file cannot be saved, so the whole analysis fails.")
    sys.exit(1)

print("\n" + "=" * 62)
print("Every step passed. The model works from this machine right now.")
print("If a case still has no result, upload a new X-ray and watch the")
print("uvicorn window for a line starting: AI analysis failed for case")
print("=" * 62)
