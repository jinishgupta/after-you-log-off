"""A party for a visitor, from the public GitHub of the username they type.

Nothing is written to disk. Each party lives in memory, under an unguessable name, for half an hour.
"""
import json
import re
import secrets
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from checks import VISITOR_CHECKS, background, find_gossip, receipt
from gateway import GatewayError
from talk import Limits
from voices import read_out
from writer import plain_scene, write_scene

ROOT = Path(__file__).resolve().parent.parent
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
OFFSET = re.compile(r"[+-](?:0\d|1[0-4]):[0-5]\d")
# Someone is waiting, so give Gemini less time than the nightly party gets.
QUICK = (("gemini-3.8-flash", 0), ("gemini-3.5-flash-lite", 0), ("gemini-3.5-flash-lite", 1))


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Visits:
    def __init__(self, guest_url, limits=None, minutes=30, keep=20):
        self.guest_url, self.limits = guest_url.rstrip("/"), limits or Limits(6, 40)
        self.minutes, self.keep = minutes, keep
        self.lock, self.door = threading.Lock(), threading.BoundedSemaphore(2)
        self.parties, self.stock_sounds = {}, {}

    def facts(self, login, offset):
        query = urllib.parse.urlencode({"user": login, "offset": offset})
        try:
            with urllib.request.urlopen(f"{self.guest_url}/facts?{query}", timeout=45) as r:
                cards = json.load(r)["facts"]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise Problem(404, "GitHub has no one by that name. Check the spelling.") from None
            raise Problem(502, "GitHub did not answer. Try again in a minute.") from None
        except (OSError, ValueError, KeyError):
            raise Problem(502, "GitHub did not answer. Try again in a minute.") from None
        if not any(c["kind"] == "commit" for c in cards):
            raise Problem(404, "That account has no public commits in its own repos, so there is nothing to gossip about.")
        return cards

    def voice(self, line, stock=False):
        """MP3 bytes, or None. The page reads the line out itself if there is no recording."""
        key = (line["speaker"], line["text"])
        if stock and key in self.stock_sounds:
            return self.stock_sounds[key]
        try:
            sound = read_out(line)
        except GatewayError as e:
            print(f"visit: no voice: {e}", file=sys.stderr)
            return None
        if stock:
            self.stock_sounds[key] = sound
        return sound

    def start(self, login, offset, visitor):
        """Return the scene for this username. Raises Problem with something worth telling the visitor."""
        login = login.strip().lstrip("@")
        if not LOGIN.fullmatch(login):
            raise Problem(400, "Type a GitHub username, such as octocat.")
        if not OFFSET.fullmatch(offset):
            offset = "+00:00"
        who = (login.lower(), offset)
        with self.lock:
            ready = next((p["scene"] for p in self.parties.values() if p["who"] == who), None)
        if ready:
            return ready
        if not self.door.acquire(blocking=False):
            raise Problem(503, "Two other parties are being set up. Try again in half a minute.")
        try:
            if not self.limits.take(visitor):
                raise Problem(429, "That is all the parties we can throw today. Santa's is still going.")
            return self.build(login, offset, who)
        finally:
            self.door.release()

    def build(self, login, offset, who):
        today = date.today()
        facts = self.facts(login, offset)
        findings = receipt(find_gossip(facts, today, VISITOR_CHECKS), 5)
        lines = write_scene(findings, tries=QUICK, timeout=8)[0] if findings else None
        lines = lines or plain_scene(findings)
        stock = json.loads((ROOT / "fixtures/scene.json").read_text(encoding="utf-8"))
        extras = [stock["shh"], stock["freeze"], *stock["canned"]]
        with ThreadPoolExecutor(4) as pool:
            sounds = [*pool.map(self.voice, lines), *pool.map(lambda ln: self.voice(ln, True), extras)]
        id_ = secrets.token_urlsafe(16)
        said = [{"speaker": ln["speaker"], "text": ln["text"], "mood": ln.get("mood"),
                 **({"audio": f"/audio/visit/{id_}/{i}"} if sounds[i] else {})} for i, ln in enumerate([*lines, *extras])]
        n = len(lines)
        scene = {"who": "guest", "name": login, "visit": id_, "staged": False, "can_nag": False,
                 "lines": said[:n], "shh": said[n], "freeze": said[n + 1], "canned": said[n + 2:],
                 "receipt": [{k: f[k] for k in ("id", "check", "title", "detail", "sources")} for f in findings[:3]]}
        with self.lock:
            self.parties[id_] = {"who": who, "scene": scene, "findings": findings + background(facts, today), "sounds": sounds}
            while len(self.parties) > self.keep:
                self.parties.pop(next(iter(self.parties)))
        clock = threading.Timer(self.minutes * 60, self.forget, [id_])
        clock.daemon = True
        clock.start()
        return scene

    def forget(self, id_):
        with self.lock:
            self.parties.pop(id_, None)

    def get(self, id_):
        with self.lock:
            return self.parties.get(id_)

    def sound(self, id_, i):
        party = self.get(id_)
        return party["sounds"][int(i)] if party and i.isdecimal() and int(i) < len(party["sounds"]) else None
