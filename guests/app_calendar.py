"""Calendar guest. Reads titles and times of events. Never attendees, notes or links.

It reads one calendar's private iCal feed through a Custom API connector. The secret part of
the address stays in Fly's connector, so this Sprite never sees it and cannot change anything.
"""
import calendar
import hashlib
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from common import card, local
from gateway import call

DAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


def unescape(text):
    return text.replace("\\n", " ").replace("\\N", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\").strip()


def read(ics):
    """The events in a feed, each as {NAME: (value, params)}. Nested alarms are ignored."""
    lines = []
    for raw in ics.splitlines():
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    out, now, nested = [], None, 0
    for line in lines:
        if line == "BEGIN:VEVENT":
            now, nested = {}, 0
        elif now is None:
            continue
        elif line == "END:VEVENT":
            out.append(now)
            now = None
        elif line.startswith("BEGIN:"):
            nested += 1
        elif line.startswith("END:"):
            nested -= 1
        elif not nested and ":" in line:
            head, value = line.split(":", 1)
            name, *params = head.split(";")
            now.setdefault(name, []).append((value, dict(p.split("=", 1) for p in params if "=" in p)))
    return out


def moment(value, params):
    """A date for all-day events, otherwise a time with its zone."""
    if len(value) == 8:
        return datetime.strptime(value, "%Y%m%d").date()
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    zone = ZoneInfo(params["TZID"].strip('"')) if params.get("TZID") else timezone.utc
    return datetime.strptime(value, "%Y%m%dT%H%M%S").replace(tzinfo=zone)


def as_time(m):
    return m if isinstance(m, datetime) else datetime(m.year, m.month, m.day, tzinfo=timezone.utc)


def repeats(first, rule, until_limit):
    """Dates for the simple repeats people use: every N days, weeks (on given days), months or years."""
    r = dict(p.split("=", 1) for p in rule.split(";") if "=" in p)
    step, count = int(r.get("INTERVAL", 1)), int(r.get("COUNT", 0))
    last = min(until_limit, as_time(moment(r["UNTIL"], {}))) if "UNTIL" in r else until_limit
    if "UNTIL" in r and len(r["UNTIL"]) == 8:
        last = min(until_limit, last + timedelta(days=1))
    days = sorted(DAYS.index(d[-2:]) for d in r["BYDAY"].split(",")) if r.get("BYDAY") and r["FREQ"] == "WEEKLY" else None
    made = 0
    for n in range(20000):
        if r["FREQ"] == "DAILY":
            batch = [first + timedelta(days=n * step)]
        elif r["FREQ"] == "WEEKLY":
            week = first + timedelta(weeks=n * step)
            batch = [week + timedelta(days=d - first.weekday()) for d in days] if days else [week]
        elif r["FREQ"] in ("MONTHLY", "YEARLY"):
            months = first.month - 1 + n * step * (12 if r["FREQ"] == "YEARLY" else 1)
            year, month = first.year + months // 12, months % 12 + 1
            batch = [first.replace(year=year, month=month)] if first.day <= calendar.monthrange(year, month)[1] else []
        else:
            batch = [first] if n == 0 else []
        for b in batch:
            if as_time(b) < as_time(first):
                continue
            if as_time(b) > last or (count and made >= count):
                return
            made += 1
            yield b


def events(ics, now, days=400):
    since, found = now - timedelta(days=days), []
    parsed = read(ics)
    # One changed date in a series arrives as its own event. It replaces the original date.
    moved = {(e["UID"][0][0], as_time(moment(*e["RECURRENCE-ID"][0]))) for e in parsed if "RECURRENCE-ID" in e and "UID" in e}
    for e in parsed:
        if "DTSTART" not in e or e.get("STATUS", [("", {})])[0][0] == "CANCELLED":
            continue
        uid = e.get("UID", [("", {})])[0][0]
        first = moment(*e["DTSTART"][0])
        rule = e.get("RRULE", [(None, {})])[0][0]
        skip = {as_time(moment(v, p)) for value, p in e.get("EXDATE", []) for v in value.split(",")}
        for when in repeats(first, rule, now) if rule else [first]:
            t = as_time(when)
            if since <= t <= now and t not in skip and not (rule and (uid, t) in moved):
                title = unescape(e.get("SUMMARY", [("Busy", {})])[0][0]) or "Busy"
                found.append((when, title[:80], bool(rule or "RECURRENCE-ID" in e), uid))
    return sorted(found, key=lambda f: as_time(f[0]))[-400:]


def facts(me):
    ics = call("custom_api", me.get("calendar_path", "/basic.ics"), account=me["calendar_connector"]).decode("utf-8", "replace")
    out = []
    for when, title, recurring, uid in events(ics, datetime.now(timezone.utc)):
        stamp = when.isoformat() if type(when) is date else when.astimezone(timezone.utc).isoformat()
        id_ = hashlib.sha256(f"{uid}{stamp}".encode()).hexdigest()[:10]
        out.append(card(f"cal-{id_}", "calendar", "event", local(stamp, me["utc_offset"]), f"Event: {title}",
                        "https://calendar.google.com/calendar/r/day/" + local(stamp, me["utc_offset"])[:10].replace("-", "/"),
                        title=title, recurring=recurring))
    return out
