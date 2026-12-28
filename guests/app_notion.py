"""Notion guest. Reads titles, target dates and to-do counts of the listed pages. Never passes on page text."""
import hashlib
import re
from datetime import date, datetime

from common import card
from gateway import call_json

HEADERS = {"Notion-Version": "2026-03-11"}
TYPED = re.compile(r"\b(?:target|due)\b:?\s*@?([A-Za-z]+ \d{1,2},? \d{4}|\d{1,2} [A-Za-z]+ \d{4}|\d{4}-\d\d-\d\d)", re.I)


def typed_date(text):
    """A target written as ordinary words, such as Target: March 1, 2026."""
    found = TYPED.search(text)
    for shape in ("%B %d %Y", "%b %d %Y", "%d %B %Y", "%d %b %Y", "%Y-%m-%d") if found else ():
        try:
            return datetime.strptime(found[1].replace(",", ""), shape).date().isoformat()
        except ValueError:
            pass
    return None


def title_of(page):
    for prop in page["properties"].values():
        if prop["type"] == "title":
            return "".join(t["plain_text"] for t in prop["title"]).strip() or "Untitled"
    return "Untitled"


def todos_and_target(page_id):
    done = total = 0
    target, cursor = None, ""
    while True:
        more = f"&start_cursor={cursor}" if cursor else ""
        got = call_json("notion", f"/v1/blocks/{page_id}/children?page_size=100{more}", headers=HEADERS)
        for b in got["results"]:
            if b["type"] == "to_do":
                total += 1
                done += b["to_do"]["checked"]
            elif b["type"] == "paragraph" and not target:
                for t in b["paragraph"]["rich_text"]:
                    if t["type"] == "mention" and t["mention"]["type"] == "date":
                        target = t["mention"]["date"]["start"][:10]
                target = target or typed_date("".join(t["plain_text"] for t in b["paragraph"]["rich_text"]))
        if not got.get("has_more"):
            return done, total, target
        cursor = got["next_cursor"]


def facts(me):
    out = []
    for page_id in me["notion_pages"]:
        page = call_json("notion", f"/v1/pages/{page_id}", headers=HEADERS)
        title = title_of(page)
        done, total, target = todos_and_target(page_id)
        dates = [p["date"]["start"][:10] for p in page["properties"].values() if p["type"] == "date" and p["date"]]
        target = dates[0] if dates else target
        text = f"Page: {title}."
        if target:
            d = date.fromisoformat(target)
            text += f" Target {d.day} {d.strftime('%B %Y')}."
        if total:
            text += f" {done} of {total} done"
        out.append(card("nt-" + hashlib.sha256(page_id.replace("-", "").encode()).hexdigest()[:10], "notion", "page",
                        (target or page["last_edited_time"][:10]) + "T00:00:00", text, page["url"],
                        title=title, target=target, done=done, total=total))
    return out
