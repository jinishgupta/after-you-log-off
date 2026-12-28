"""One guest, one app. GUEST=github|calendar|notion. Only the host can reach this service."""
import importlib
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import settings  # noqa: E402
from gateway import GatewayError  # noqa: E402

GUEST = os.environ.get("GUEST", "")
if GUEST not in ("github", "calendar", "notion"):
    raise SystemExit("GUEST must be github, calendar or notion")
guest = importlib.import_module(f"app_{GUEST}")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path != "/facts":
            status, body = 404, {"error": "Ask for /facts"}
        else:
            try:
                if GUEST == "github" and "user" in query:
                    cards = guest.public_facts(query["user"], query.get("offset", "+00:00"))
                else:
                    cards = guest.facts(settings(query.get("who", "")))
                status, body = 200, {"guest": GUEST, "facts": cards}
            except KeyError as e:
                status, body = 400, {"error": f"Missing setting or field: {e}"}
            except LookupError:
                status, body = 404, {"error": "No such GitHub user"}
            except ValueError as e:
                status, body = 400, {"error": str(e)}
            except GatewayError as e:
                status, body = 502, {"error": str(e)}
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8090))
    print(f"{GUEST} guest on {port}", flush=True)
    ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), port), Handler).serve_forever()
