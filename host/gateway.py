"""Call services through the Sprites connector gateway. No keys are ever held here."""
import functools
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request


class GatewayError(Exception):
    pass


@functools.lru_cache(maxsize=None)
def base_url(provider, account=None):
    """account is the connector's name in Fly, needed when there can be several of one kind."""
    if not shutil.which("sprite-env"):
        # Only on your own computer, only for the length of one command. See tools/record_voices.py.
        if provider == "gemini" and os.environ.get("GEMINI_API_KEY"):
            return "https://generativelanguage.googleapis.com"
        raise GatewayError(f"no {provider} connector here, because this is not a Sprite")
    out = subprocess.run(["sprite-env", "connectors", "list"],
                         capture_output=True, text=True, timeout=20)
    try:
        connected = json.loads(out.stdout)["connections"]
    except (ValueError, KeyError):
        raise GatewayError(f"could not look up the {provider} connector") from None
    # Match exactly. Searching by name can return a different app that merely looks similar.
    for c in connected:
        if c["provider"] == provider and account in (None, c.get("display_name")):
            return c["gateway_base_url"].rstrip("/")
    raise GatewayError(f"{account or provider} is not connected to this Sprite")


def call(provider, path, body=None, headers=None, method=None, timeout=60, account=None):
    """Return the raw response bytes. A dict body is sent as JSON."""
    headers = dict(headers or {})
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode()
        headers.setdefault("Content-Type", "application/json")
    base = base_url(provider, account)
    if base.startswith("https://generativelanguage."):
        headers["x-goog-api-key"] = os.environ["GEMINI_API_KEY"]
    req = urllib.request.Request(base + path, data=body, headers=headers,
                                 method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        quota = re.search(r'"quotaId": "([\w-]+)"', e.read(20000).decode("utf-8", "replace")) if e.code == 429 else None
        raise GatewayError(f"{provider} answered {e.code}" + (f" ({quota[1]})" if quota else "")) from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise GatewayError(f"{provider} is unreachable: {e}") from None


def call_json(*args, **kwargs):
    return json.loads(call(*args, **kwargs))
