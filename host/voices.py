"""The performances. Gemini acts the lines; Deepgram is the backup and does the listening."""
import base64
import hashlib
import re
import sys
import time
import urllib.parse
from pathlib import Path

from gateway import GatewayError, call, call_json

MODEL = "gemini-3.8-flash-tts"
SPARE = "gemini-3.8-flash-lite-tts"  # same voices, and its own free daily allowance
CACHE = Path(__file__).resolve().parent.parent / "data" / "voices"

# voice, who they are, backup voice
CAST = {
    "calendar": ("Kore", "bossy party gossip, crisp and quick", "aura-2-helena-en"),
    "github": ("Algenib", "gravelly, tired, bone-dry", "aura-2-zeus-en"),
    "notion": ("Achernar", "soft, prim, easily hurt", "aura-2-luna-en"),
}
MOODS = {
    "gleeful": "delighted, holding back a laugh", "smug": "smug and unhurried", "bossy": "brisk and certain",
    "deadpan": "completely flat", "wounded": "hurt, with a small wobble", "panicked": "hushed panic, too fast",
}
TAGS = re.compile(r"<(?:short pause|laugh|sigh|whispers)>")


def direction(line):
    how = re.sub(r"[^\w ,.'-]", "", str(line.get("delivery") or ""))[:90] or MOODS.get(line.get("mood"), "natural")
    return f"{CAST[line['speaker']][1]}; {how}"


def act(line, model=MODEL):
    """WAV bytes from Gemini."""
    # Fly's Gemini connector allows generateContent. It refuses the newer interactions call.
    out = call_json("gemini", f"/v1beta/models/{model}:generateContent", timeout=60, body={
        "contents": [{"role": "user", "parts": [
            {"text": line.get("say") or line["text"], "speechMetadata": {"style": direction(line)}}]}],
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": CAST[line["speaker"]][0]}}}}})
    for c in out.get("candidates", []):
        for part in c.get("content", {}).get("parts", []):
            if part.get("inlineData", {}).get("data"):
                return base64.b64decode(part["inlineData"]["data"])
    raise GatewayError("gemini returned no audio")


def read_out(line):
    """MP3 bytes from Deepgram. Clear, but it cannot take direction."""
    query = urllib.parse.urlencode({"model": CAST[line["speaker"]][2], "encoding": "mp3"})
    return call("deepgram", f"/v1/speak?{query}", body={"text": line["text"]}, timeout=30)


def perform(line, patient=False):
    """Return (bytes, extension). Finished takes are kept, so a rerun only records what changed."""
    key = hashlib.sha256("|".join([MODEL, CAST[line["speaker"]][0], direction(line), line.get("say") or line["text"]]).encode()).hexdigest()[:20]
    kept = CACHE / f"{key}.wav"
    for ext in ("mp3", "wav"):  # tools/shrink_voices.py makes the MP3s, which load six times faster
        if (take := kept.with_suffix("." + ext)).exists():
            return take.read_bytes(), ext
    turns = [(m, w) for m in (MODEL, SPARE) for w in ((0, 20, 45) if patient else (0,))]
    spent = set()
    for model, wait in turns:
        if model in spent:
            continue
        time.sleep(wait)
        try:
            audio = act(line, model)
        except GatewayError as e:
            why = e
            if "429" not in str(e) or "PerDay" in str(e):
                spent.add(model)  # waiting a minute will not help
            elif patient:
                print("Gemini asked us to slow down. Waiting.", file=sys.stderr)
            continue
        if patient:
            CACHE.mkdir(parents=True, exist_ok=True)
            kept.write_bytes(audio)
        return audio, "wav"
    try:
        return read_out(line), "mp3"
    except GatewayError as e:
        raise GatewayError(f"{why}; {e}") from None


def listen(audio, content_type):
    out = call_json("deepgram", "/v1/listen?model=nova-3&smart_format=true&keyterm=Sleigh&keyterm=Notion&keyterm=GitHub", body=audio,
                    headers={"Content-Type": content_type}, timeout=15)
    return out["results"]["channels"][0]["alternatives"][0]["transcript"].strip()
