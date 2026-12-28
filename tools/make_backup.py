"""Save Santa's live party as plain files in docs/, for GitHub Pages or any web host. No server, no keys.

  python tools/make_backup.py https://your-party.sprites.app
"""
import json
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, OUT = ROOT / "web/dist", ROOT / "docs"
if len(sys.argv) != 2:
    raise SystemExit(__doc__)
LIVE = sys.argv[1].rstrip("/")


def fetch(path):
    with urllib.request.urlopen(LIVE + path, timeout=60) as r:
        return r.read()

scene = json.loads(fetch("/api/party"))
if scene["who"] != "santa" or not scene["staged"]:
    raise SystemExit("Only Santa's staged party may be published.")
if OUT.exists():
    if not (OUT / "party.json").exists():
        raise SystemExit("docs/ holds something else, so nothing was changed.")
    shutil.rmtree(OUT)
shutil.copytree(SITE, OUT)
(OUT / "audio").mkdir()
for ln in [*scene["lines"], scene["shh"], scene["freeze"], *scene["canned"]]:
    if ln.get("audio"):
        name = Path(ln["audio"]).name
        (OUT / "audio" / name).write_bytes(fetch(ln["audio"]))
        ln["audio"] = f"audio/{name}"
(OUT / "party.json").write_text(json.dumps({**scene, "backup": True, "can_nag": False}, ensure_ascii=False), encoding="utf-8")
(OUT / ".nojekyll").touch()
print(f"Saved to {OUT}: {sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6:.1f} MB")
