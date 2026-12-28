"""Serve one party. PARTY=santa is the public one; PARTY=me runs as a separate, private service."""
import gzip
import json
import mimetypes
import os
import secrets
import sys
from functools import lru_cache
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "host"))

from gateway import GatewayError, call_json  # noqa: E402
from talk import Limits, Voices, reply  # noqa: E402
from visit import Problem, Visits  # noqa: E402

PARTY = os.environ.get("PARTY", "santa")
if PARTY not in ("santa", "me"):
    raise SystemExit("PARTY must be santa or me")
DATA, SITE = ROOT / "data" / PARTY, ROOT / "web" / "dist"
LIMITS = Limits(int(os.environ.get("ASKS_PER_VISITOR", 8)), int(os.environ.get("ASKS_PER_DAY", 100)))
VOICES = Voices()
VISITS = Visits(os.environ.get("GITHUB_GUEST", "http://facts--party-github.sprite.internal"),
                Limits(int(os.environ.get("PARTIES_PER_VISITOR", 6)), int(os.environ.get("PARTIES_PER_DAY", 40))))
MAX_BODY = 600_000  # about 8 seconds of compressed speech, with room to spare
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("font/woff2", ".woff2")


def inside(folder, path):
    """The file at path, only if it really is inside folder."""
    target = (folder / path.lstrip("/")).resolve()
    return target if target.is_relative_to(folder.resolve()) and target.is_file() else None


@lru_cache(maxsize=32)
def squeezed(path, changed):
    """A page file, compressed. `changed` is its modified time, so a new version is compressed again."""
    return gzip.compress(path.read_bytes(), 9, mtime=0)


def load(name, missing=None):
    try:
        return json.loads((DATA / name).read_text(encoding="utf-8"))
    except FileNotFoundError:
        if missing is None:
            raise
        return missing


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def send(self, status, body, kind="application/json", headers=()):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True  # the visitor left before the end

    def file(self, path, cache):
        kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        headers = [("Cache-Control", cache)]
        if kind.startswith("text/"):
            headers.append(("Vary", "Accept-Encoding"))
            if "gzip" in self.headers.get("Accept-Encoding", ""):
                return self.send(200, squeezed(path, path.stat().st_mtime_ns), kind, [*headers, ("Content-Encoding", "gzip")])
        self.send(200, path.read_bytes(), kind, headers)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/api/party":
            try:
                scene = load("scene.json")
            except FileNotFoundError:
                return self.send(503, {"error": "The party has not started yet. Come back in a few minutes."})
            return self.send(200, {**scene, "can_nag": PARTY == "me" and bool(os.environ.get("NAG_REPO"))},
                             headers=[("Cache-Control", "no-store")])
        if path.startswith("/audio/reply/"):
            got = VOICES.get(path.rsplit("/", 1)[1])
            return self.send(200, *got, headers=[("Cache-Control", "no-store")]) if got else self.send(404, {"error": "No such recording"})
        if path.startswith("/audio/visit/"):
            id_, _, i = path[len("/audio/visit/"):].partition("/")
            got = VISITS.sound(id_, i)
            return self.send(200, got, "audio/mpeg", [("Cache-Control", "no-store")]) if got else self.send(404, {"error": "No such recording"})
        if path.startswith("/audio/"):
            found = inside(DATA / "audio", path[len("/audio/"):])
            return self.file(found, "no-cache") if found else self.send(404, {"error": "No such recording"})
        found = inside(SITE, path) or (inside(SITE, "index.html") if "." not in path else None)
        if not found:
            return self.send(404, {"error": "Not found"})
        self.file(found, "public, max-age=31536000, immutable" if "/assets/" in path else "no-cache")

    do_HEAD = do_GET

    def visitor(self):
        jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return jar["guest"].value[:64] if "guest" in jar else None

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            size = int(self.headers.get("Content-Length", 0))
        except ValueError:
            size = -1
        if not 0 < size <= MAX_BODY:
            # Swallow a moderate overrun, or the sender sees a dropped connection instead of this message.
            left = min(max(size, 0), 8_000_000)
            while left > 0 and (chunk := self.rfile.read(min(left, 65536))):
                left -= len(chunk)
            self.close_connection = True
            return self.send(413, {"error": "That was too long. Keep it under 8 seconds."})
        body = self.rfile.read(size)
        # A custom header cannot be sent by another site's form, so this blocks forged requests.
        if self.headers.get("X-Party") != "1":
            return self.send(403, {"error": "Open the party page to do this."})
        if path == "/api/talk":
            return self.talk(body)
        if path == "/api/visit" and PARTY == "santa":
            return self.visit(body)
        if path == "/api/nag" and PARTY == "me":
            return self.nag(body)
        self.send(404, {"error": "Not found"})

    def known(self):
        """This visitor's cookie, and the header that sets one if they are new."""
        guest = self.visitor()
        if guest:
            return guest, []
        guest = secrets.token_urlsafe(12)
        return guest, [("Set-Cookie", f"guest={guest}; Path=/; HttpOnly; SameSite=Lax; Max-Age=86400")]

    def visit(self, body):
        try:
            asked = json.loads(body)
            login, offset = str(asked.get("user", ""))[:60], str(asked.get("offset", ""))[:6]
        except (ValueError, AttributeError):
            return self.send(400, {"error": "Type a GitHub username, such as octocat."})
        guest, extra = self.known()
        try:
            self.send(200, VISITS.start(login, offset, guest), headers=[*extra, ("Cache-Control", "no-store")])
        except Problem as e:
            self.send(e.status, {"error": str(e)}, headers=extra)

    def before(self):
        """The last few questions and answers, which the page remembers so that we do not have to."""
        try:
            said = json.loads(unquote(self.headers.get("X-Before", "")[:6000]))
            return [(str(q)[:300], str(a)[:400]) for q, a in said][-3:]
        except (ValueError, TypeError):
            return []

    def talk(self, body):
        kind = self.headers.get("Content-Type", "").split(";")[0].strip()
        text, audio = "", b""
        if kind == "application/json":
            try:
                text = str(json.loads(body).get("text", ""))[:300]
            except (ValueError, AttributeError):
                return self.send(400, {"error": "Could not read that question."})
        elif kind.startswith("audio/"):
            audio = body
        else:
            return self.send(415, {"error": "Send speech or text."})
        guest, extra = self.known()
        if self.headers.get("X-Visit"):
            party = VISITS.get(self.headers["X-Visit"])
            if not party:
                return self.send(410, {"error": "This party is over. Type your username again to start another."})
            scene, findings, owner = party["scene"], party["findings"], party["scene"]["name"]
        else:
            party, scene, owner = None, load("scene.json"), "Santa Claus" if PARTY == "santa" else ""
            findings = load("findings.json") + load("known.json", [])
        self.send(200, reply(scene, findings, LIMITS, VOICES, guest, text, audio, kind, plain=bool(party),
                             owner=owner, before=self.before()), headers=extra)

    def nag(self, body):
        """The only thing that writes to an account, and only when its owner clicks."""
        repo = os.environ.get("NAG_REPO")
        try:
            wanted = json.loads(body).get("id")
        except (ValueError, AttributeError):
            wanted = None
        item = next((f for f in load("findings.json") if f["id"] == wanted), None)
        if not repo or not item:
            return self.send(404, {"error": "That item is no longer on the note."})
        try:
            issue = call_json("github", f"/repos/{repo}/issues", body={
                "title": f"Finish it: {item['title']}",
                "body": f"{item['detail']}\n\nYour apps were talking about this at the party."})
            self.send(200, {"url": issue["html_url"]})
        except (GatewayError, KeyError) as e:
            print(f"nag: {e}", file=sys.stderr)
            self.send(502, {"error": "GitHub did not accept the issue. Check the GitHub connector."})

    def log_message(self, fmt, *args):
        if os.environ.get("DEBUG"):
            super().log_message(fmt, *args)


if __name__ == "__main__":
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", 8080))
    print(f"Party for {PARTY} at http://{host}:{port}", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
