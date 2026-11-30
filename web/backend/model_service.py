"""Asks the MUFSAL knee model for a grade.

The model itself (KL-FuseNet: ConvNeXt-Base + ResNet-50 + GeM) runs on our Hugging Face Space
(Sarahalshalaan/mufsal-knee-api), because it needs more memory than the site has. This file only
sends the X-ray there and reads the answer, so the site needs no torch and works the same on
every computer and on Render.

.env:
    MODEL_API_URL   https://sarahalshalaan-mufsal-knee-api.hf.space
    MODEL_API_KEY   the same secret that is saved in the Space (never put it on GitHub)
"""
import base64
import json
import os
import ssl
import urllib.request

TIMEOUT = 180     # seconds: a sleeping Space needs a minute or two to wake up


def _tls_context():
    """The TLS settings for the call below.

    Python 3.13 turned ssl.VERIFY_X509_STRICT on by default. On top of verifying the chain it
    adds checks from RFC 5280, among them that every CA certificate carries an Authority Key
    Identifier. An antivirus that scans encrypted connections (Kaspersky, ESET and others) does
    not let the real certificate through: it re-signs the traffic with one of its own, and that
    one often has no Authority Key Identifier. On such a machine the call below fails with
    CERTIFICATE_VERIFY_FAILED, ai_analysis.py swallows the error, and the case is saved with no
    result at all - which is what happened here.

    Clearing that one flag gives back the behaviour of Python 3.12. It is NOT the same as turning
    verification off: check_hostname stays True and verify_mode stays CERT_REQUIRED, so the
    certificate chain and the host name are both still checked, and an unknown or wrong
    certificate is still refused.
    """
    ctx = ssl.create_default_context()
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return ctx


def predict(image_bytes):
    """image_bytes -> dict(grade, confidence, within1, severe, probs[5], gradcam_png bytes).
    Raises if the Space is not set up, cannot be reached or refuses the image."""
    url = os.environ.get("MODEL_API_URL", "").rstrip("/")
    if not url:
        raise RuntimeError("MODEL_API_URL is not set in .env")

    req = urllib.request.Request(
        url + "/predict",
        data=image_bytes,
        headers={"Content-Type": "application/octet-stream",
                 "X-Api-Key": os.environ.get("MODEL_API_KEY", "")},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=_tls_context()) as answer:
        r = json.loads(answer.read())

    r["gradcam_png"] = base64.b64decode(r["gradcam_png"])
    return r
