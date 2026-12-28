"""Visitors type a username. Only public things may be read, and nothing may be kept or shared."""
import sys
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "host"), str(ROOT / "guests")]
import app_github  # noqa: E402
import visit  # noqa: E402
from checks import VISITOR_CHECKS, background, find_gossip  # noqa: E402
from gateway import GatewayError  # noqa: E402
from talk import Limits  # noqa: E402
from writer import MAX_WORDS, line_problems, plain_scene  # noqa: E402

TODAY = date(2026, 12, 29)


def fact(i, when, message, repo="game"):
    return {"id": f"c{i}", "app": "github", "kind": "commit", "date": when, "text": "x", "source_url": "https://github.com/x",
            "data": {"repo": repo, "message": message}}


def project(when, commits, repo="game"):
    return {"id": f"r-{repo}", "app": "github", "kind": "repo", "date": when, "text": "x", "source_url": "",
            "data": {"repo": repo, "commits": commits, "first_commit": when[:10], "has_readme": True}}


BUSY = [fact(i, f"2026-04-{4 + i:02d}T02:1{i}:00", "fix") for i in range(8)] + [project("2026-04-11T02:17:00", 8)]


class PublicOnly(unittest.TestCase):
    def test_private_repos_forks_and_secrets_never_come_along(self):
        def repo(name, **k):
            return {"full_name": f"ann/{name}", "private": False, "visibility": "public", "fork": False, "owner": {"login": "Ann"}, **k}
        repos = [repo("open"), repo("hidden", private=True), repo("internal", visibility="private"), repo("copy", fork=True),
                 repo("other", owner={"login": "bob"}), {k: v for k, v in repo("unsure").items() if k != "private"}]
        asked = []

        def api(_, path, **k):
            asked.append(path)
            if path == "/users/ann":
                return {"name": "Ann Lee"}
            if path.startswith("/users/ann/repos"):
                return repos
            return [{"sha": "a" * 7, "html_url": "", "author": None, "commit": {"message": m, "author": {"name": n, "date": "2026-05-01T10:00:00Z"}}}
                    for m, n in (("ok then", "Ann Lee"), ("mail me@example.com", "ann"), ("key sk_live_abcdefghij0123456789", "ann"), ("theirs", "Bob"))]
        with mock.patch.object(app_github, "call_json", side_effect=api), mock.patch.object(app_github, "call"):
            got = app_github.public_facts("ann", "+05:30")
        self.assertEqual([p for p in asked if "/commits" in p], ["/repos/ann/open/commits?per_page=100"])
        self.assertEqual([c["data"]["message"] for c in got if c["kind"] == "commit"], ["ok then", "", ""])

    def test_only_real_usernames_reach_github(self):
        with mock.patch.object(app_github, "call_json") as api:
            for bad in ("", "../user", "a/b", "a b", "-a", "a-", "a--b", "x" * 41, "a?b=c", "a\n"):
                self.assertRaises(ValueError, app_github.public_facts, bad, "+00:00")
                self.assertIsNone(visit.LOGIN.fullmatch(bad), bad)
        api.assert_not_called()


class Gossip(unittest.TestCase):
    def test_what_public_commits_give_away(self):
        got = {f["check"]: f["detail"] for f in find_gossip(BUSY, TODAY, VISITOR_CHECKS)}
        self.assertEqual(got["same message"], 'Wrote "fix" 8 times')
        self.assertEqual(got["gone quiet"], 'No commits since 11 Apr. The last one said "fix"')
        self.assertNotIn("weekend work", got)  # 3 of 8 is too few to tease about
        away = [fact(i, f"2026-11-{d:02d}T12:00:00", f"part {i}") for i, d in enumerate((7, 8, 14, 15, 21, 23))]
        self.assertEqual([f["detail"] for f in find_gossip(away, TODAY, VISITOR_CHECKS)], ["5 of 6 commits were on a weekend"])
        self.assertEqual(find_gossip([fact(1, "2026-12-28T10:00:00", "hello")], TODAY, VISITOR_CHECKS), [])

    def test_background_answers_plain_questions(self):
        got = {f["id"]: f["detail"] for f in background(BUSY, TODAY)}
        self.assertEqual(got["know-latest"], '11 Apr at 2:17 am in game: "fix"')
        self.assertEqual((got["know-projects"], got["know-hours"]), ("game 8", "8 after midnight"))
        self.assertEqual(background([], TODAY), [])

    def test_the_plain_scene_is_always_true(self):
        found = find_gossip(BUSY, TODAY, VISITOR_CHECKS)
        for lines in (plain_scene(found), plain_scene([])):
            self.assertEqual([p for ln in lines for p in line_problems(ln, found)], [])
            self.assertTrue(all(len(ln["text"].split()) <= MAX_WORDS for ln in lines))
        self.assertGreater(len(plain_scene(found)), 5)


class Parties(unittest.TestCase):
    def setUp(self):
        self.visits = visit.Visits("http://guest", Limits(2, 3), keep=2)
        for target, new in ((self.visits, "facts"), (visit, "read_out"), (visit, "write_scene")):
            p = mock.patch.object(target, new)
            setattr(self, new, p.start())
            self.addCleanup(p.stop)
        self.facts.return_value, self.read_out.return_value, self.write_scene.return_value = BUSY, b"mp3", (None, ["busy"])

    def refused(self, *a):
        with self.assertRaises(visit.Problem) as e:
            self.visits.start(*a)
        return e.exception.status

    def test_a_party_is_private_and_short_lived(self):
        scene = self.visits.start("@Ann", "+05:30", "v")
        self.assertEqual((scene["who"], scene["name"], scene["staged"]), ("guest", "Ann", False))
        self.assertGreaterEqual(len(scene["visit"]), 20)
        self.assertEqual(self.visits.sound(scene["visit"], "0"), b"mp3")
        for id_, i in ((scene["visit"], "99"), (scene["visit"], "-1"), (scene["visit"], ""), ("guess", "0")):
            self.assertIsNone(self.visits.sound(id_, i))
        self.visits.forget(scene["visit"])
        self.assertIsNone(self.visits.get(scene["visit"]))

    def test_it_really_is_deleted_on_time(self):
        self.visits.minutes = 0.002
        id_ = self.visits.start("ann", "+05:30", "v")["visit"]
        threading.Event().wait(0.5)
        self.assertIsNone(self.visits.get(id_))

    def test_limits_and_repeats(self):
        first = self.visits.start("ann", "+05:30", "v")
        self.assertIs(self.visits.start("ANN", "+05:30", "v"), first)
        self.visits.start("ben", "+05:30", "v")
        self.assertEqual(self.refused("cat", "+05:30", "v"), 429)
        self.visits.start("cat", "+05:30", "w")
        self.assertEqual(len(self.visits.parties), 2)
        self.assertEqual(self.refused("dan", "+05:30", "x"), 429)

    def test_bad_names_and_a_full_house(self):
        self.assertEqual(self.refused("../../me", "+05:30", "v"), 400)
        self.facts.assert_not_called()
        self.visits.door.acquire(), self.visits.door.acquire()
        self.assertEqual(self.refused("ann", "+05:30", "v"), 503)

    def test_no_voice_still_gives_a_party(self):
        self.read_out.side_effect = GatewayError("down")
        scene = self.visits.start("ann", "nonsense", "v")
        self.assertNotIn("audio", scene["lines"][0])


if __name__ == "__main__":
    unittest.main()
