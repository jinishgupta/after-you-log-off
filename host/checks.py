"""Compare facts from different apps and report where they disagree.

Plain code decides what is true. The model only ever writes jokes about these findings.
"""
import re
from collections import Counter
from datetime import date, datetime, timedelta

STOP = {"the", "a", "an", "and", "of", "to", "for", "my", "start", "attempt", "ships", "ship",
        "launch", "launches", "due", "deadline", "release", "santa", "v1", "v2", "v3", "new"}
DEADLINE = re.compile(r"\b(ships?|launch(es)?|due|deadline|release[sd]?|deliver(y|s)?|demo)\b", re.I)
LAST_WORDS = re.compile(r"\b(everything|all|project|finally)( is)? (done|finished|complete)|^(done|finished|final|completed)\b", re.I)
SLEEP = re.compile(r"\b(sleep|bed ?time|early night|lights out)\b", re.I)


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 2}


def when(fact):
    return datetime.fromisoformat(fact["date"])


def nice(d):
    return f"{d.day} {d.strftime('%b')}"


def clock(d):
    return f"{d.hour % 12 or 12}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'}"


def finding(id_, check, title, detail, facts):
    return {"id": id_, "check": check, "title": title, "detail": detail,
            "fact_ids": [f["id"] for f in facts],
            "sources": [{"app": f["app"], "label": f["text"], "url": f["source_url"]} for f in facts]}


def slipped_promises(facts, today):
    for e in facts:
        if e["kind"] != "event" or not DEADLINE.search(e["data"]["title"]):
            continue
        if when(e).date() >= today:
            continue
        for r in (f for f in facts if f["kind"] == "repo"):
            if not words(e["data"]["title"]) & words(r["data"]["repo"].replace("-", " ")):
                continue
            commits = [c for c in facts if c["kind"] == "commit" and c["data"]["repo"] == r["data"]["repo"]]
            before = [c for c in commits if when(c) <= when(e)]
            if not before:
                continue
            last = max(before, key=when)
            if (when(e) - when(last)).days >= 7:
                yield finding(
                    f"slip-{r['data']['repo']}", "slipped promise", e["data"]["title"],
                    f"Promised for {nice(when(e))}. Last commit {nice(when(last))}: \"{last['data']['message']}\"",
                    [e, last])


def broken_habits(facts, today):
    for e in facts:
        if e["kind"] != "event" or not e["data"].get("recurring"):
            continue
        for c in facts:
            if (c["kind"] == "commit" and when(c).date() == when(e).date()
                    and words(e["data"]["title"]) & words(c["data"]["repo"].replace("-", " "))):
                yield finding(f"habit-{e['id']}", "broken habit", e["data"]["title"],
                              f"Same day, committed \"{c['data']['message']}\"", [e, c])
                break


def night_owl(facts, today):
    for e in facts:
        if e["kind"] != "event" or not SLEEP.search(e["data"]["title"]):
            continue
        for c in facts:
            gap = when(c) - when(e) if c["kind"] == "commit" else timedelta(-1)
            if timedelta(0) < gap < timedelta(hours=12) and when(c).hour < 5:
                yield finding(f"night-{c['id']}", "night owl", e["data"]["title"],
                              f"Committed at {clock(when(c))} that night", [e, c])


def abandoned_plans(facts, today):
    for p in facts:
        d = p["data"]
        if p["kind"] == "page" and d.get("target") and d["total"] and d["done"] < d["total"]:
            target = date.fromisoformat(d["target"])
            if target < today:
                yield finding(f"plan-{p['id']}", "abandoned plan", d["title"],
                              f"Due {nice(target)}. {d['done']} of {d['total']} done", [p])


def ghost_projects(facts, today):
    for r in facts:
        d = r["data"]
        if r["kind"] == "repo" and d["commits"] == 1 and not d["has_readme"]:
            if (today - date.fromisoformat(d["first_commit"])).days > 30:
                yield finding(f"ghost-{d['repo']}", "ghost project", d["repo"],
                              f"1 commit since {nice(date.fromisoformat(d['first_commit']))}. No README", [r])


def famous_last_words(facts, today):
    """Someone declared a project finished, then kept committing."""
    by_repo = {}
    for c in sorted((f for f in facts if f["kind"] == "commit"), key=when):
        by_repo.setdefault(c["data"]["repo"], []).append(c)
    for repo, commits in by_repo.items():
        for i, c in enumerate(commits):
            after = len(commits) - i - 1
            if LAST_WORDS.search(c["data"]["message"]) and after:
                yield finding(f"words-{repo}", "famous last words", repo,
                              f"Said \"{c['data']['message']}\", then made {after} more commit{'' if after == 1 else 's'}", [c, commits[-1]])
                break


def night_shift(facts, today):
    late = [c for c in facts if c["kind"] == "commit" and when(c).hour < 5 and (today - when(c).date()).days <= 365]
    if len(late) >= 3:
        worst = max(late, key=lambda c: (when(c).hour, when(c).minute))
        yield finding("shift-commits", "night shift", "Working after midnight",
                      f"{len(late)} commits after midnight this year. The latest was at {clock(when(worst))}", [worst])


def quiet_calendar(facts, today):
    events = [f for f in facts if f["kind"] == "event" and when(f).date() <= today]
    if events:
        last = max(events, key=when)
        if (today - when(last).date()).days > 45:
            yield finding("quiet-calendar", "quiet calendar", "Nothing on",
                          f"Last calendar event was {nice(when(last))}", [last])


def dated(d, today):
    return nice(d) + ("" if d.year == today.year else f" {d.year}")


def same_message(facts, today):
    said = [c for c in facts if c["kind"] == "commit" and c["data"]["message"]
            and not re.match(r"merge\b|initial commit|first commit", c["data"]["message"], re.I)]
    for message, n in Counter(c["data"]["message"].lower() for c in said).most_common(1):
        if n >= 3:
            same = [c for c in said if c["data"]["message"].lower() == message]
            yield finding("same-message", "same message", "One commit message, many commits",
                          f"Wrote \"{same[0]['data']['message']}\" {n} times", same[:1])


def gone_quiet(facts, today):
    """The biggest project nobody has touched for four months."""
    left = [r for r in facts if r["kind"] == "repo" and r["data"]["commits"] >= 3 and (today - when(r).date()).days > 120]
    for r in sorted(left, key=lambda r: -r["data"]["commits"])[:1]:
        last = max((c for c in facts if c["kind"] == "commit" and c["data"]["repo"] == r["data"]["repo"]), key=when)
        said = f". The last one said \"{last['data']['message']}\"" if last["data"]["message"] else ""
        yield finding(f"quiet-{r['data']['repo']}", "gone quiet", r["data"]["repo"],
                      f"No commits since {dated(when(last).date(), today)}{said}", [last])


def weekends(facts, today):
    recent = [c for c in facts if c["kind"] == "commit" and (today - when(c).date()).days <= 365]
    off = [c for c in recent if when(c).weekday() >= 5]
    if len(off) >= 5 and len(off) * 4 >= len(recent):
        yield finding("weekend-commits", "weekend work", "Weekends off",
                      f"{len(off)} of {len(recent)} commits were on a weekend", [max(off, key=when)])


# A visitor brings only their public GitHub, so these checks need nothing else.
VISITOR_CHECKS = (famous_last_words, night_shift, same_message, gone_quiet, weekends, ghost_projects)
CHECKS = (slipped_promises, abandoned_plans, broken_habits, night_owl, famous_last_words, night_shift, ghost_projects, quiet_calendar)


def find_gossip(facts, today, checks=CHECKS):
    if isinstance(today, str):
        today = date.fromisoformat(today)
    seen, out = set(), []
    for check in checks:
        for f in check(facts, today):
            if f["id"] not in seen:
                seen.add(f["id"])
                out.append(f)
    return out


def background(facts, today):
    """Plain true things the guests may use to answer questions. They are not gossip, so they stay off the note."""
    if isinstance(today, str):
        today = date.fromisoformat(today)
    out = []
    commits = sorted((f for f in facts if f["kind"] == "commit" and when(f).date() <= today), key=when)
    if commits:
        last = commits[-1]
        said = f": \"{last['data']['message']}\"" if last["data"]["message"] else ""
        out.append(finding("know-latest", "background", "Latest commit",
                           f"{dated(when(last).date(), today)} at {clock(when(last))} in {last['data']['repo']}{said}", [last]))
        by_repo = Counter(c["data"]["repo"] for c in commits)
        out.append(finding("know-projects", "background", "Recent commits in each project",
                           ", ".join(f"{repo} {n}" for repo, n in by_repo.most_common(8)), commits[-1:]))
        messages = [c for c in commits if c["data"]["message"]][-5:]
        out.append(finding("know-messages", "background", "Newest commit messages",
                           ", ".join(f"\"{c['data']['message']}\"" for c in reversed(messages)), messages))
        parts = Counter("after midnight" if when(c).hour < 5 else "in the morning" if when(c).hour < 12
                        else "in the afternoon" if when(c).hour < 18 else "in the evening" for c in commits)
        out.append(finding("know-hours", "background", "When they usually commit",
                           ", ".join(f"{n} {part}" for part, n in parts.most_common()), commits[-1:]))
    for p in [f for f in facts if f["kind"] == "page"][:4]:
        d = p["data"]
        out.append(finding(f"know-{p['id']}", "background", d["title"], "A Notion page" + (f". {d['done']} of {d['total']} boxes ticked" if d["total"] else ""), [p]))
    events = sorted((f for f in facts if f["kind"] == "event"), key=when)
    if events:
        out.append(finding("know-events", "background", "Things in the calendar",
                           ", ".join(f"{e['data']['title']} ({nice(when(e))})" for e in events[-8:]), events[-1:]))
    return out


def receipt(findings, limit=3):
    """One item per kind of slip first, so the note is varied."""
    first, rest, kinds = [], [], set()
    for f in findings:
        (rest if f["check"] in kinds else first).append(f)
        kinds.add(f["check"])
    return (first + rest)[:limit]
