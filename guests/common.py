"""Shared by all guests: settings, time zones and the fact card."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "host"))


def settings(who):
    """who.json says which repos, calendar and pages belong to each person."""
    path = Path(os.environ.get("WHO_FILE", ROOT / "who.json"))
    people = json.loads(path.read_text(encoding="utf-8"))
    if who not in people:
        raise KeyError(who)
    return people[who]


def local(stamp, offset):
    """An ISO time in the person's own clock, without the zone."""
    if len(stamp) == 10:
        return stamp + "T00:00:00"
    sign = -1 if offset.startswith("-") else 1
    h, m = offset.lstrip("+-").split(":")
    zone = timezone(sign * timedelta(hours=int(h), minutes=int(m)))
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(zone).strftime("%Y-%m-%dT%H:%M:%S")


def card(id_, app, kind, date, text, url, **data):
    return {"id": id_, "app": app, "kind": kind, "date": date, "text": text[:160], "source_url": url or "", "data": data}
