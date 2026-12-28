"""Throw tonight's party: collect facts, find the gossip, write the scene, record the voices.

  python host/run_party.py --who santa --facts fixtures/facts.json --offline   (on a PC)
  python3 host/run_party.py --who santa                                         (on the Sprite)
"""
import argparse
import json
import os
import shutil
import sys
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "host"))

from checks import background, find_gossip, receipt  # noqa: E402
from gateway import GatewayError  # noqa: E402
from voices import perform  # noqa: E402
from writer import scene_problems, write_scene  # noqa: E402

SAFE = [
    {"speaker": "calendar", "text": "Are they gone? They're gone. Turn it up!", "cites": [], "mood": "gleeful"},
    {"speaker": "notion", "text": "I had gossip. Then I reorganised it, and now I can't find it.", "cites": [], "mood": "wounded"},
    {"speaker": "github", "text": "I have evidence. I'm just not in the mood.", "cites": [], "mood": "deadpan"},
    {"speaker": "calendar", "text": "Then we dance. I've scheduled it.", "cites": [], "mood": "bossy"},
]


def collect(who):
    """Ask each guest for its fact cards over the private network."""
    guests = json.loads(os.environ.get("GUESTS", "{}"))
    if not guests:
        raise SystemExit("Set GUESTS to a JSON map of app name to URL, or pass --facts")
    facts, missing = [], []
    for app, url in guests.items():
        try:
            with urllib.request.urlopen(f"{url.rstrip('/')}/facts?who={who}", timeout=90) as r:
                cards = json.load(r)["facts"]
        except (OSError, ValueError, KeyError) as e:
            print(f"{app} did not come to the party: {e}", file=sys.stderr)
            missing.append(app)
            continue
        # A guest may only speak for its own app.
        facts += [c for c in cards if c.get("app") == app]
    return {"who": who, "today": date.today().isoformat(), "facts": facts, "missing": missing}


def match_cites(lines, findings):
    """The saved scene cites Santa's sample facts. Point each cite at the live finding of the same kind."""
    kinds = {}
    for f in findings:
        kinds.setdefault(f["id"].split("-")[0], f["id"])
    return [{**ln, "cites": [c if any(c == f["id"] for f in findings) else kinds.get(c.split("-")[0], c)
                             for c in ln["cites"]]} for ln in lines]


def build(facts, by_hand):
    findings = find_gossip(facts["facts"], facts["today"])
    stock = json.loads((ROOT / "fixtures/scene.json").read_text(encoding="utf-8"))
    lines, why = (None, ["asked to"]) if by_hand else write_scene(findings, "he" if facts["who"] == "santa" else "they")
    writer = "gemini"
    if lines is None:
        print("Using the hand-written scene:", "; ".join(why), file=sys.stderr)
        writer = "hand"
        # The saved scene is about Santa's facts. If those changed, it is no longer true.
        saved = match_cites(stock["lines"], findings)
        ok = facts["who"] == "santa" and not scene_problems(saved, findings)
        lines = saved if ok else SAFE
    slips = [{k: f[k] for k in ("id", "check", "title", "detail", "sources")} for f in receipt(findings)]
    if facts["who"] == "santa":
        # Strangers can open his GitHub, but his calendar and Notion links lead to a private account.
        slips = [{**s, "sources": [src if src["app"] == "github" else {**src, "url": ""} for src in s["sources"]]} for s in slips]
    return {"who": facts["who"], "staged": facts["who"] == "santa", "writer": writer,
            "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "lines": lines, "shh": stock["shh"], "freeze": stock["freeze"], "canned": stock["canned"],
            "receipt": slips}, findings


def record(scene, folder):
    """Record every line. If the voices stop partway, keep what we have: the page reads out the rest."""
    folder.mkdir(parents=True, exist_ok=True)
    everything = [("line", ln) for ln in scene["lines"]] + [("shh", scene["shh"]), ("freeze", scene["freeze"])] \
        + [("canned", ln) for ln in scene["canned"]]
    for i, (kind, ln) in enumerate(everything):
        try:
            sound, ext = perform(ln, patient=True)
        except GatewayError as e:
            print(f"Recorded {i} of {len(everything)}, then stopped ({e}). Run this again later to do the rest.", file=sys.stderr)
            return i
        name = f"{i:02d}-{kind}.{ext}"
        (folder / name).write_bytes(sound)
        print(f"  recorded {i + 1} of {len(everything)}", flush=True)
        ln["audio"] = f"/audio/{name}"
    return len(everything)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--who", choices=("santa", "me"), default="santa")
    p.add_argument("--facts", help="read facts from a file instead of the guests")
    p.add_argument("--offline", action="store_true", help="no Gemini and no Deepgram")
    p.add_argument("--hand-written", action="store_true", help="record voices, but use the hand-written scene")
    p.add_argument("--if-changed", action="store_true", help="keep the current party unless the gossip is new")
    a = p.parse_args()

    facts = json.loads(Path(a.facts).read_text(encoding="utf-8")) if a.facts else collect(a.who)
    if facts["who"] != a.who:
        raise SystemExit(f"Those facts are about {facts['who']}, not {a.who}")
    current = ROOT / "data" / a.who / "findings.json"
    if a.if_changed and current.exists():
        if facts.get("missing"):
            return print(f"Keeping last night's party, because {', '.join(facts['missing'])} did not answer.")
        if json.loads(current.read_text(encoding="utf-8")) == find_gossip(facts["facts"], facts["today"]):
            return print("No new gossip. The party stays as it is.")
    scene, findings = build(facts, a.offline or a.hand_written)

    # Build beside the live party, then swap, so visitors never see half of one.
    live, fresh = ROOT / "data" / a.who, ROOT / "data" / f"{a.who}.new"
    shutil.rmtree(fresh, ignore_errors=True)
    fresh.mkdir(parents=True)
    if not a.offline:
        record(scene, fresh / "audio")
    (fresh / "scene.json").write_text(json.dumps(scene, ensure_ascii=False, indent=1), encoding="utf-8")
    (fresh / "findings.json").write_text(json.dumps(findings, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.who == "santa":  # your own party answers from the gossip alone, so nothing more of yours goes to Gemini
        known = background(facts["facts"], facts["today"])
        (fresh / "known.json").write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(live, ignore_errors=True)
    fresh.rename(live)
    print(f"Party ready for {a.who}: {len(scene['lines'])} lines, {len(findings)} findings, written by {scene['writer']}")


if __name__ == "__main__":
    main()
