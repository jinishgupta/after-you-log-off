"""Someone walked in and asked a question. One guest answers, awkwardly."""
import random
import secrets
import sys
import threading
from collections import OrderedDict
from datetime import datetime, timezone

from gateway import GatewayError
from voices import listen, perform, read_out
from writer import write_reply


class Limits:
    """Per visitor and per day, so visitors cannot use up the free allowances."""

    def __init__(self, per_visitor=5, per_day=100):
        self.per_visitor, self.per_day = per_visitor, per_day
        self.lock, self.day, self.total, self.visitors = threading.Lock(), None, 0, {}

    def take(self, visitor):
        with self.lock:
            today = datetime.now(timezone.utc).date()
            if today != self.day:
                self.day, self.total, self.visitors = today, 0, {}
            used = self.visitors.get(visitor, 0)
            if used >= self.per_visitor or self.total >= self.per_day:
                return False
            self.visitors[visitor] = used + 1
            self.total += 1
            return True


class Voices:
    """Answers waiting to be spoken. The words go out at once and the page fetches the voice after."""

    def __init__(self, keep=40):
        self.keep, self.lock, self.lines = keep, threading.Lock(), OrderedDict()

    def add(self, line, plain=False):
        id_ = secrets.token_urlsafe(9)
        with self.lock:
            self.lines[id_] = {"line": line, "plain": plain, "lock": threading.Lock(), "sound": None}
            while len(self.lines) > self.keep:
                self.lines.popitem(last=False)
        return id_

    def get(self, id_):
        """(bytes, content type), or None. Each answer is only ever recorded once."""
        with self.lock:
            entry = self.lines.get(id_)
        if not entry:
            return None
        with entry["lock"]:
            if entry["sound"] is None:
                try:
                    sound, kind = (read_out(entry["line"]), "mp3") if entry["plain"] else perform(entry["line"])
                    entry["sound"] = (sound, "audio/mpeg" if kind == "mp3" else "audio/wav")
                except GatewayError as e:
                    print(f"talk: no voice: {e}", file=sys.stderr)
                    entry["sound"] = False
        return entry["sound"] or None


def saved_reply(scene, question=""):
    return {**random.choice(scene["canned"]), "question": question, "saved": True}


def reply(scene, findings, limits, voices, visitor, text="", audio=b"", content_type="", plain=False,
          owner="", before=()):
    if not limits.take(visitor):
        return saved_reply(scene, text)
    try:
        question = text.strip() or (listen(audio, content_type) if audio else "")
        if not question:
            return {**saved_reply(scene), "heard": False}
        answer, comeback = write_reply(question, findings, owner, before)

        def spoken(line):
            return {"speaker": line["speaker"], "text": line["text"], "mood": line["mood"],
                    "audio": f"/audio/reply/{voices.add(line, plain)}"}
        return {**spoken(answer), "question": question, "saved": False, **({"then": spoken(comeback)} if comeback else {})}
    except (GatewayError, KeyError, IndexError, ValueError) as e:
        print(f"talk: saved reply used: {e}", file=sys.stderr)
        return saved_reply(scene, text)
