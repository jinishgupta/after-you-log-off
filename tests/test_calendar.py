import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "host"), str(ROOT / "guests")]
import app_calendar  # noqa: E402
import app_github  # noqa: E402
import app_notion  # noqa: E402
from checks import find_gossip  # noqa: E402

NOW = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)


def feed(*events):
    body = "".join("BEGIN:VEVENT\r\n" + "\r\n".join(e) + "\r\nEND:VEVENT\r\n" for e in events)
    return f"BEGIN:VCALENDAR\r\n{body}END:VCALENDAR\r\n"


def dates(*events, now=NOW):
    return [f[0].strftime("%m-%d") for f in app_calendar.events(feed(*events), now)]


class Calendar(unittest.TestCase):
    def test_santas_file(self):
        got = app_calendar.events((ROOT / "seed/santa.ics").read_text(encoding="utf-8"), NOW)
        self.assertEqual([(t, r) for _, t, r, _ in got],
                         [("Start diet (attempt 203)", True), ("Sleep early", False), ("Sleigh v2 ships", False)])

    def test_weekly_on_days_with_a_skip_and_a_move(self):
        gym = ["UID:g", "SUMMARY:Gym", "DTSTART;TZID=Asia/Kolkata:20261201T070000"]
        self.assertEqual(dates([*gym, "RRULE:FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=20261217T235959Z", "EXDATE;TZID=Asia/Kolkata:20261208T070000"],
                               [*gym[:2], "DTSTART;TZID=Asia/Kolkata:20261211T070000", "RECURRENCE-ID;TZID=Asia/Kolkata:20261210T070000"]),
                         ["12-01", "12-03", "12-11", "12-15", "12-17"])

    def test_counts_all_day_and_future(self):
        self.assertEqual(dates(["DTSTART;VALUE=DATE:20261220", "RRULE:FREQ=DAILY;COUNT=3"]), ["12-20", "12-21", "12-22"])
        self.assertEqual(dates(["DTSTART:20270105T100000Z"]), [])
        self.assertEqual(dates(["DTSTART:20261101T100000Z", "STATUS:CANCELLED"]), [])

    def test_folded_and_escaped_titles_and_alarms(self):
        got = app_calendar.events(feed(["DTSTART:20261201T100000Z", "SUMMARY:Lunch\\, then", "  a nap", "BEGIN:VALARM",
                                        "SUMMARY:Wrong", "END:VALARM", "DESCRIPTION:secret"]), NOW)
        self.assertEqual(got[0][1], "Lunch, then a nap")

    def test_cards_feed_the_gossip_and_leak_nothing(self):
        ics = feed(["UID:x@y", "DTSTART:20261218T070000Z", "SUMMARY:Sleigh v2 ships", "ATTENDEE:mailto:elf@example.com",
                    "DESCRIPTION:secret plan", "LOCATION:Roof"])
        with mock.patch.object(app_calendar, "call", return_value=ics.encode()):
            cards = app_calendar.facts({"calendar_connector": "Santa calendar", "utc_offset": "+02:00"})
        self.assertEqual(cards[0]["date"], "2026-12-18T09:00:00")
        for word in ("elf@", "secret", "Roof"):
            self.assertNotIn(word, str(cards))
        commit = {"id": "c", "app": "github", "kind": "commit", "date": "2026-12-02T03:12:00", "text": "x", "source_url": "",
                  "data": {"repo": "sleigh-v2", "message": "final final"}}
        repo = {**commit, "id": "r", "kind": "repo", "data": {"repo": "sleigh-v2", "commits": 2, "first_commit": "2026-11-20", "has_readme": True}}
        self.assertIn("slip-sleigh-v2", [f["id"] for f in find_gossip([*cards, commit, repo], "2026-12-28")])


class NotionDates(unittest.TestCase):
    def test_typed_targets(self):
        for text in ("Target: @March 1, 2026", "Type Target: March 1, 2026 as the first line", "due 1 Mar 2026", "Target 2026-03-01"):
            self.assertEqual(app_notion.typed_date(text), "2026-03-01")
        for text in ("Our target is happiness", "Target: Smarch 1, 2026", "March 1, 2026"):
            self.assertIsNone(app_notion.typed_date(text))


class GitHub(unittest.TestCase):
    def test_only_the_owners_commits_count(self):
        def commit(sha, name, login=None):
            return {"sha": sha, "html_url": "", "author": login and {"login": login},
                    "commit": {"message": sha, "author": {"name": name, "date": "2026-05-01T10:00:00Z"}}}
        found = [commit("linked", "X", "Owner"), commit("unlinked", "The Owner"), commit("teammate", "Friend", "friend")]
        me = {"github_repos": ["a/b"], "utc_offset": "+00:00", "github_author": "owner", "github_names": ["the owner"]}
        with mock.patch.object(app_github, "call_json", return_value=found), mock.patch.object(app_github, "call"):
            self.assertEqual([c["data"].get("message") for c in app_github.facts(me)], ["linked", "unlinked", None])


if __name__ == "__main__":
    unittest.main()
