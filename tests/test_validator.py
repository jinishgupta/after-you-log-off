import base64
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "host"))
import run_party  # noqa: E402
import talk  # noqa: E402
import voices  # noqa: E402
import writer  # noqa: E402
from checks import find_gossip  # noqa: E402
from gateway import GatewayError  # noqa: E402

FACTS = json.loads((ROOT / "fixtures/facts.json").read_text(encoding="utf-8"))
SCENE = json.loads((ROOT / "fixtures/scene.json").read_text(encoding="utf-8"))
FOUND = find_gossip(FACTS["facts"], FACTS["today"])


def line(text, cites=(), speaker="github"):
    return {"speaker": speaker, "text": text, "cites": list(cites), "mood": "deadpan"}


class Validator(unittest.TestCase):
    def test_number_words_are_checked_too(self):
        for text, want in (("fourteen commits", {"14"}), ("the eighteenth", {"18"}), ("twenty three times", {"23"}), ("at four fifty", {"4", "50"}),
                           ("the twenty-first", {"20"}), ("dozens", {"12"}), ("one of us", set()), ("twenty one", {"21"}), ("both of them", set())):
            self.assertEqual(writer.numbers_in(text), want, text)

    def test_hand_written_scene_is_valid(self):
        self.assertEqual(writer.scene_problems(SCENE["lines"], FOUND), [])
        for ln in [SCENE["shh"], SCENE["freeze"], *SCENE["canned"]]:
            self.assertEqual(writer.line_problems(ln, FOUND), [])

    def test_rejects_what_it_should(self):
        for bad in (line("He committed 47 times.", ["slip-sleigh-v2"]),
                    line("Attempt 203."),
                    line("Seven of six done.", ["plan-nt-elf"]),
                    line("He did it.", ["made-up"]),
                    line('It says "delete Christmas".', ["slip-sleigh-v2"]),
                    line("word " * 19),
                    line("Hello.", speaker="slack"),
                    line(""), "not a line", {}):
            self.assertTrue(writer.line_problems(bad, FOUND), bad)

    def test_retries_once_then_gives_up(self):
        with mock.patch.object(writer, "ask", return_value=[line("99 lies.")] * 5) as ask:
            self.assertIsNone(writer.write_scene(FOUND)[0])
            self.assertEqual(ask.call_count, 2)

    def test_gemini_down_is_reported(self):
        with mock.patch.object(writer, "ask", side_effect=GatewayError("down")), mock.patch.object(writer.time, "sleep"):
            self.assertEqual(writer.write_scene(FOUND), (None, ["down"]))


def spoken(sound):
    return {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(sound).decode()}}]}}]}


class Scene(unittest.TestCase):
    def test_a_busy_gemini_is_asked_again(self):
        good = [{**ln, "delivery": ""} for ln in run_party.match_cites(SCENE["lines"], FOUND)]
        with mock.patch.object(writer, "ask", side_effect=[GatewayError("503"), [], good]) as ask, \
                mock.patch.object(writer.time, "sleep") as nap:
            self.assertEqual(writer.write_scene(FOUND), (good, []))
        self.assertEqual([c.args[0] for c in nap.call_args_list], [0, 5, 0])
        self.assertIn("rejected", ask.call_args.args[1])
        with mock.patch.object(writer, "ask", side_effect=GatewayError("503")), mock.patch.object(writer.time, "sleep"):
            self.assertEqual(writer.write_scene(FOUND), (None, ["503"]))


class Nightly(unittest.TestCase):
    def night(self, facts, **extra):
        """Run --if-changed against last night's party. Returns True if a new one was written."""
        base = json.loads((ROOT / "fixtures/facts.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            live = Path(d) / "data/santa"
            live.mkdir(parents=True)
            (live / "findings.json").write_text(json.dumps(find_gossip(base["facts"], base["today"])), encoding="utf-8")
            with mock.patch.object(run_party, "ROOT", Path(d)), mock.patch.object(run_party, "record"), \
                    mock.patch.object(run_party, "collect", return_value={**base, "facts": facts(base["facts"]), **extra}), \
                    mock.patch.object(run_party, "build", return_value=({"lines": [], "writer": "x"}, [])) as built, \
                    mock.patch.object(sys, "argv", ["x", "--if-changed"]):
                run_party.main()
        return built.called

    def test_only_new_gossip_makes_a_new_party(self):
        self.assertFalse(self.night(lambda f: f))
        self.assertTrue(self.night(lambda f: [c for c in f if c["id"] != "cal-sleigh"]))
        self.assertFalse(self.night(lambda f: [], missing=["github"]))


class LiveIds(unittest.TestCase):
    def test_saved_scene_works_with_live_ids(self):
        facts = json.loads((ROOT / "fixtures/facts.json").read_text(encoding="utf-8"))
        for i, f in enumerate(facts["facts"]):
            f["id"] = f"{f['id'].split('-')[0]}-live{i}"
            f["source_url"] = "https://example.com/"
        scene, _ = run_party.build(facts, True)
        links = {s["app"]: s["url"] for r in scene["receipt"] for s in r["sources"]}
        self.assertTrue(links["github"])
        self.assertEqual((links["calendar"], links["notion"]), ("", ""))
        self.assertEqual([ln["text"] for ln in scene["lines"]], [ln["text"] for ln in SCENE["lines"]])


class Voices(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = mock.patch.object(voices, "CACHE", Path(tmp.name))
        p.start()
        self.addCleanup(p.stop)

    def test_spoken_words_match_the_subtitles(self):
        for ln in [*SCENE["lines"], SCENE["shh"], SCENE["freeze"], *SCENE["canned"]]:
            plain = lambda t: re.findall(r"[\w']+", voices.TAGS.sub(" ", t))  # noqa: E731
            self.assertEqual(plain(ln.get("say") or ln["text"]), plain(ln["text"]))

    def test_direction_reaches_gemini_and_takes_are_kept(self):
        answer = spoken(b"RIFF")
        with mock.patch.object(voices, "call_json", return_value=answer) as api:
            for _ in range(2):
                self.assertEqual(voices.perform(SCENE["lines"][0], patient=True), (b"RIFF", "wav"))
        self.assertEqual(api.call_count, 1)
        said = api.call_args.kwargs["body"]["contents"][0]["parts"][0]
        self.assertIn("whisper", said["speechMetadata"]["style"])
        self.assertIn("<laugh>", said["text"])

    def test_small_copies_are_preferred(self):
        with mock.patch.object(voices, "call_json", return_value=spoken(b"RIFF")):
            voices.perform(SCENE["shh"], patient=True)
        take = next(voices.CACHE.glob("*.wav"))
        take.with_suffix(".mp3").write_bytes(b"small")
        self.assertEqual(voices.perform(SCENE["shh"]), (b"small", "mp3"))

    def test_waits_when_told_to_slow_down(self):
        answer = spoken(b"RIFF")
        with mock.patch.object(voices, "call_json", side_effect=[GatewayError("gemini answered 429"), answer]), \
                mock.patch.object(voices.time, "sleep") as nap:
            self.assertEqual(voices.perform(SCENE["shh"], patient=True)[1], "wav")
        self.assertEqual([c.args[0] for c in nap.call_args_list], [0, 20])

    def test_spare_model_when_the_day_is_used_up(self):
        used = GatewayError("gemini answered 429 (GenerateRequestsPerDayPerProjectPerModel-FreeTier)")
        with mock.patch.object(voices, "call_json", side_effect=[used, spoken(b"RIFF")]) as api, \
                mock.patch.object(voices.time, "sleep") as nap:
            self.assertEqual(voices.perform(SCENE["shh"], patient=True), (b"RIFF", "wav"))
        self.assertIn(voices.SPARE, api.call_args.args[1])
        self.assertEqual([c.args[0] for c in nap.call_args_list], [0, 0])

    def test_a_failure_partway_keeps_finished_lines(self):
        scene = json.loads(json.dumps(SCENE))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(
                run_party, "perform", side_effect=[(b"a", "wav"), (b"b", "wav"), GatewayError("gemini answered 429")]):
            self.assertEqual(run_party.record(scene, Path(d) / "audio"), 2)
        self.assertEqual(["audio" in ln for ln in scene["lines"][:3]], [True, True, False])

    def test_deepgram_is_the_backup(self):
        with mock.patch.object(voices, "call_json", side_effect=GatewayError("gemini answered 500")), \
                mock.patch.object(voices, "call", return_value=b"mp3") as dg:
            self.assertEqual(voices.perform(SCENE["lines"][0]), (b"mp3", "mp3"))
        self.assertNotIn("<", dg.call_args.kwargs["body"]["text"])


class Talk(unittest.TestCase):
    def setUp(self):
        self.voices = talk.Voices()

    def test_a_rejected_line_gets_a_second_try(self):
        def take(answer, comeback="It was me."):
            return [{"answer": line(answer), "comeback": line(comeback, speaker="notion")}]
        with mock.patch.object(writer, "ask", side_effect=[take("It was 99 times."), take("No comment.")]) as ask:
            answer, comeback = writer.write_reply("Why?", FOUND, "Santa", [("Who?", "github: Me.")])
        self.assertEqual((answer["text"], comeback["text"]), ("No comment.", "It was me."))
        self.assertIn("Owner: Who?\ngithub: Me.", ask.call_args.args[1])
        self.assertIn("rejected", ask.call_args.args[1])
        self.assertEqual(writer.pick(take("Fine.", "It was 99 times."), FOUND)[1], None)
        self.assertEqual(writer.pick([None, {}, *take("It was 99."), *take("Fine.")], FOUND)[0]["text"], "Fine.")
        self.assertEqual(writer.pick([{"answer": line("Fine."), "comeback": line("Same guest.")}], FOUND)[1], None)
        with mock.patch.object(writer, "ask", return_value=take("It was 99 times.")), self.assertRaises(GatewayError):
            writer.write_reply("Why?", FOUND)

    def ask(self, limits=None, **kw):
        return talk.reply(SCENE, FOUND, limits or talk.Limits(), self.voices, "v", **kw)

    def test_good_reply(self):
        with mock.patch.object(talk, "write_reply", return_value=(line("No."), line("Yes."))), \
                mock.patch.object(talk, "perform", return_value=(b"wav", "wav")) as spoke:
            r = self.ask(text="Were you talking about me?")
            self.assertFalse(r["saved"])
            self.assertEqual((r["text"], r["then"]["text"]), ("No.", "Yes."))
            self.assertNotEqual(r["audio"], r["then"]["audio"])
            id_ = r["audio"].rsplit("/", 1)[1]
            self.assertEqual([self.voices.get(id_), self.voices.get(id_)], [(b"wav", "audio/wav")] * 2)
            self.assertEqual(spoke.call_count, 1)
            self.assertIsNone(self.voices.get("made-up"))

    def test_failures_use_saved_replies(self):
        with mock.patch.object(talk, "write_reply", side_effect=GatewayError("down")):
            self.assertTrue(self.ask(text="hi")["saved"])
        with mock.patch.object(talk, "listen", return_value=""):
            self.assertFalse(self.ask(audio=b"x", content_type="audio/webm")["heard"])

    def test_limits(self):
        lim = talk.Limits(per_visitor=2, per_day=3)
        self.assertEqual([lim.take(v) for v in "aaabb"], [True, True, False, True, False])


if __name__ == "__main__":
    unittest.main()
