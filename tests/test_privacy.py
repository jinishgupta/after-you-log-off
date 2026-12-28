"""The public party must never serve private data, and the repo must never hold any."""
import gzip
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECRET = "PRIVATE-7f3a"
with socket.socket() as _s:
    _s.bind(("127.0.0.1", 0))
    PORT = _s.getsockname()[1]


class PublicServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A throwaway copy, so the real data folder is never touched.
        cls.tmp = Path(tempfile.mkdtemp())
        for d in ("host", "fixtures"):
            shutil.copytree(ROOT / d, cls.tmp / d, ignore=shutil.ignore_patterns("__pycache__"))
        (cls.tmp / "web/dist").mkdir(parents=True)
        (cls.tmp / "web/dist/index.html").write_text("<p>party</p>")
        subprocess.run([sys.executable, "host/run_party.py", "--facts", "fixtures/facts.json", "--offline"],
                       cwd=cls.tmp, check=True, capture_output=True)
        (cls.tmp / "data/me/audio").mkdir(parents=True)
        for f in ("scene.json", "findings.json", "audio/a.mp3"):
            (cls.tmp / "data/me" / f).write_text(SECRET)
        (cls.tmp / "who.json").write_text(SECRET)
        cls.proc = subprocess.Popen([sys.executable, "host/server.py"], cwd=cls.tmp,
                                    env={**os.environ, "PARTY": "santa", "PORT": str(PORT)},
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                cls.ask("GET", "/")
                break
            except OSError:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @staticmethod
    def ask(method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        out = r.status, r.read().decode(errors="replace"), dict(r.getheaders())
        c.close()
        return out

    def test_party_is_santas(self):
        status, body, _ = self.ask("GET", "/api/party")
        self.assertEqual((status, json.loads(body)["who"]), (200, "santa"))

    def test_private_files_cannot_be_reached(self):
        for path in ("/audio/../../me/scene.json", "/audio/..%2f..%2fme%2fscene.json", "/../data/me/scene.json",
                     "/..%5c..%5cwho.json", "/audio/..%5c..%5cme%5cscene.json", "/%2e%2e/%2e%2e/who.json",
                     "/data/me/scene.json", "/who.json"):
            _, body, _ = self.ask("GET", path)
            self.assertNotIn(SECRET, body, path)

    def test_pages_are_compressed_when_asked(self):
        c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
        c.request("GET", "/", headers={"Accept-Encoding": "gzip"})
        r = c.getresponse()
        self.assertEqual((r.getheader("Content-Encoding"), gzip.decompress(r.read())), ("gzip", b"<p>party</p>"))
        c.close()
        _, body, headers = self.ask("GET", "/")
        self.assertEqual((body, headers.get("Content-Encoding")), ("<p>party</p>", None))

    def test_public_party_cannot_write(self):
        status, _, _ = self.ask("POST", "/api/nag", '{"id":"slip-sleigh-v2"}', {"X-Party": "1"})
        self.assertEqual(status, 404)

    def test_visitor_party_rules(self):
        js = {"Content-Type": "application/json"}
        self.assertEqual(self.ask("POST", "/api/visit", '{"user":"ann"}', js)[0], 403)
        for bad in ('{"user":"../me"}', "[]", "{", '{"user":" "}'):
            self.assertEqual(self.ask("POST", "/api/visit", bad, {**js, "X-Party": "1"})[0], 400, bad)
        self.assertEqual(self.ask("GET", "/audio/visit/guess/0")[0], 404)
        self.assertEqual(self.ask("POST", "/api/talk", '{"text":"hi"}', {**js, "X-Party": "1", "X-Visit": "guess"})[0], 410)

    def test_talk_rules(self):
        q, js = '{"text":"hi"}', {"Content-Type": "application/json"}
        self.assertEqual(self.ask("POST", "/api/talk", q, js)[0], 403)
        self.assertEqual(self.ask("POST", "/api/talk", "x" * 700_000, {**js, "X-Party": "1"})[0], 413)
        self.assertEqual(self.ask("POST", "/api/talk", "[", {**js, "X-Party": "1"})[0], 400)
        status, body, headers = self.ask("POST", "/api/talk", q, {**js, "X-Party": "1"})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["saved"])
        for odd in ("[[1]]", "%5B%5B%22a%22%2C%22b%22%5D%5D", "nonsense", "7"):
            self.assertEqual(self.ask("POST", "/api/talk", q, {**js, "X-Party": "1", "X-Before": odd})[0], 200, odd)
        self.assertIn("HttpOnly", headers["Set-Cookie"])


class Repo(unittest.TestCase):
    def test_no_personal_details_or_keys(self):
        import re
        home = re.escape(Path.home().name)
        bad = re.compile(rf"{home}|[\w.]+@(?!example\.com)[\w-]+\.(?:com|ai|in|org)\b|AIza[\w-]{{20}}|gh[pousr]_\w{{20}}|ntn_\w{{20}}", re.I)
        skip = {"node_modules", "dist", "data", "__pycache__", ".claude", ".git", "who.json", "SUBMISSION.md", "package-lock.json"}
        for folder, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in skip]
            for f in (Path(folder) / n for n in files if n not in skip):
                if f.suffix in {".py", ".ts", ".tsx", ".json", ".md", ".css", ".html", ".ps1", ".ics"}:
                    # Santa's two staged repos and the backup page are public, so links to them are fine.
                    text = re.sub(r"https://github\.com/[\w-]+/(?:sleigh-v2|santa-diet)/|https://github\.com/[\w-]+/after-you-log-off\b|https://[\w-]+\.github\.io/after-you-log-off/", "", f.read_text(encoding="utf-8"))
                    hit = bad.search(text)
                    self.assertIsNone(hit, f"{f.relative_to(ROOT)}: {hit and hit.group()}")


if __name__ == "__main__":
    unittest.main()
