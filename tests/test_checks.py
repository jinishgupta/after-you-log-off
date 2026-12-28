import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "host"))
from checks import find_gossip, receipt  # noqa: E402

FACTS = json.loads((ROOT / "fixtures/facts.json").read_text(encoding="utf-8"))


def run(facts, today=FACTS["today"]):
    return {f["id"]: f for f in find_gossip(facts, today)}


class Checks(unittest.TestCase):
    def setUp(self):
        self.facts = copy.deepcopy(FACTS["facts"])

    def get(self, id_):
        return next(f for f in self.facts if f["id"] == id_)

    def test_santa_trips_every_check(self):
        self.assertEqual(set(run(self.facts)), {
            "slip-sleigh-v2", "habit-cal-diet", "night-gh-sleigh-2", "plan-nt-elf", "ghost-santa-diet"})

    def test_developer_habits(self):
        def commit(i, date, message):
            return {"id": f"c{i}", "app": "github", "kind": "commit", "date": date, "text": "x", "source_url": "",
                    "data": {"repo": "game", "message": message}}
        got = run([commit(1, "2026-04-02T01:10:00", "EVERYTHING DONE"), commit(2, "2026-04-02T03:22:00", "fix"),
                   commit(3, "2026-04-03T02:00:00", "fix again")])
        self.assertEqual(got["words-game"]["detail"], 'Said "EVERYTHING DONE", then made 2 more commits')
        self.assertEqual(got["shift-commits"]["detail"], "3 commits after midnight this year. The latest was at 3:22 am")
        self.assertNotIn("words-game", run([commit(1, "2026-04-02T01:10:00", "done")]))

    def test_details_are_true(self):
        got = run(self.facts)
        self.assertEqual(got["slip-sleigh-v2"]["detail"], 'Promised for 18 Dec. Last commit 2 Dec: "final final"')
        self.assertIn("3:12 am", got["night-gh-sleigh-2"]["detail"])
        self.assertIn("0 of 6", got["plan-nt-elf"]["detail"])

    def test_every_finding_points_at_real_facts(self):
        ids = {f["id"] for f in self.facts}
        for f in run(self.facts).values():
            self.assertTrue(f["fact_ids"] and set(f["fact_ids"]) <= ids)

    def test_finished_plan_is_not_gossip(self):
        self.get("nt-elf")["data"]["done"] = 6
        self.assertNotIn("plan-nt-elf", run(self.facts))

    def test_future_deadline_is_not_gossip(self):
        self.get("cal-sleigh")["date"] = "2027-02-01T09:00:00"
        self.assertNotIn("slip-sleigh-v2", run(self.facts))

    def test_recent_work_is_not_a_slip(self):
        self.get("gh-sleigh-2")["date"] = "2026-12-16T12:00:00"
        self.assertNotIn("slip-sleigh-v2", run(self.facts))

    def test_moving_an_event_changes_the_gossip(self):
        self.get("cal-sleigh")["date"] = "2026-12-20T09:00:00"
        self.assertIn("20 Dec", run(self.facts)["slip-sleigh-v2"]["detail"])

    def test_daytime_commit_is_not_night_owl(self):
        self.get("gh-sleigh-2")["date"] = "2026-12-02T08:12:00"
        self.assertNotIn("night-gh-sleigh-2", run(self.facts))

    def test_missing_apps_do_not_crash(self):
        for app in ("github", "calendar", "notion"):
            run([f for f in self.facts if f["app"] != app])
        self.assertEqual(run([]), {})

    def test_receipt_is_short_and_varied(self):
        r = receipt(list(run(self.facts).values()))
        self.assertEqual(len(r), 3)
        self.assertEqual(len({f["check"] for f in r}), 3)


if __name__ == "__main__":
    unittest.main()
