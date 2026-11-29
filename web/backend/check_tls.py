"""MUFSAL - why does Python refuse the HTTPS certificate?

Run it:   venv\\Scripts\\python check_tls.py

The browser opens the Space but Python will not, so something is replacing the certificate
on the way, or this machine's trust store is incomplete. This prints which sites fail and
who signed the certificate that Python is being shown. It sends no data anywhere and
changes nothing.
"""
import os
import re
import socket
import ssl
import sys

HOSTS = [
    "sarahalshalaan-mufsal-knee-api.hf.space",   # the Space
    "huggingface.co",                            # same company, different host
    "pypi.org",                                  # unrelated, very widely trusted
    "www.google.com",                            # unrelated
]

# programs that put themselves between the browser and the internet by signing their own
# certificates. One of these in the chain below is the answer.
INTERCEPTORS = [
    "Kaspersky", "ESET", "Avast", "AVG", "Bitdefender", "Sophos", "Norton", "Symantec Endpoint",
    "McAfee", "Trend Micro", "Webroot", "Malwarebytes", "F-Secure", "Dr.Web", "Comodo Internet",
    "Fortinet", "FortiGate", "Zscaler", "Netskope", "Blue Coat", "Cisco Umbrella", "Forcepoint",
    "Palo Alto", "Sophos SSL", "Charles Proxy", "Fiddler", "mitmproxy", "Proxyman", "BurpSuite",
]

print(f"python  {sys.version.split()[0]}")
print(f"openssl {ssl.OPENSSL_VERSION}")
try:
    import certifi
    print(f"certifi {certifi.__version__} -> {certifi.where()}")
except Exception:
    print("certifi not installed in this environment")
for var in ("SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "HTTPS_PROXY", "HTTP_PROXY"):
    if os.environ.get(var):
        print(f"  {var} = {os.environ[var]}")

print("\n--- 1. which sites does Python accept? " + "-" * 24)
results = {}
for h in HOSTS:
    try:
        with socket.create_connection((h, 443), timeout=20) as s:
            with ssl.create_default_context().wrap_socket(s, server_hostname=h):
                pass
        results[h] = None
        print(f"  [ ok ] {h}")
    except Exception as e:
        results[h] = str(e)
        print(f"  [FAIL] {h}\n         {e}")

failed = [h for h, e in results.items() if e]
print()
if not failed:
    print("  Every site passes now. The certificate problem has gone away -")
    print("  upload a new X-ray and the analysis should work.")
elif len(failed) == len(HOSTS):
    print("  Every site fails, so this is not about the Space at all: something on this")
    print("  machine or this network is replacing certificates, or the trust store is broken.")
else:
    print(f"  {len(failed)} of {len(HOSTS)} fail. Note which ones - that narrows it down.")

print("\n--- 2. who signed the certificate Python is shown? " + "-" * 13)
for h in HOSTS:
    ctx = ssl._create_unverified_context()
    names = []
    try:
        with socket.create_connection((h, 443), timeout=20) as s:
            with ctx.wrap_socket(s, server_hostname=h) as t:
                try:
                    chain = t.get_unverified_chain()          # Python 3.13+
                except AttributeError:
                    der = t.getpeercert(binary_form=True)
                    chain = [der] if der else []
        for der in chain:
            for run in re.findall(rb"[\x20-\x7e]{4,}", der):
                for word in re.findall(r"[A-Za-z][A-Za-z0-9 .,'&\-]{3,48}", run.decode("ascii", "replace")):
                    word = word.strip()
                    if len(word) < 5 or word in names:
                        continue
                    if any(k in word for k in ("CA", "Root", "Inc", "LLC", "Ltd", "GmbH", "Authority",
                                               "Trust", "Sign", "Certif", "Security", "Antivirus",
                                               "Anti-Virus", "Proxy", "Firewall")):
                        names.append(word)
    except Exception as e:
        print(f"  {h}: could not read the chain ({e})")
        continue
    print(f"  {h}")
    for n in names[:8]:
        print(f"      {n}")
    hit = [k for k in INTERCEPTORS if any(k.lower() in n.lower() for n in names)]
    if hit:
        print(f"      >>> this chain was signed by: {', '.join(hit)}")

print("\n--- 3. what to do " + "-" * 45)
print("""  If a program name appeared above (antivirus, firewall, proxy), that program is
  opening your HTTPS traffic and re-signing it. Turn off its "HTTPS scanning" /
  "SSL scanning" / "encrypted connection scanning" setting and run this again.

  If nothing recognisable appeared and every site fails, try a different network -
  a phone hotspot is the quickest test. A university or company network can do the
  same thing as an antivirus.

  Do NOT turn off certificate checking in model_service.py. It would hide the
  problem, send the X-ray to whoever is intercepting, and it is the kind of thing
  the examiners ask about in a medical system.""")
