"""Run on a Sprite to see what each connector offers and whether it answers. Changes nothing.

  python3 tools/probe.py github notion gemini deepgram
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "host"))
from gateway import GatewayError, call  # noqa: E402

TRY = {
    "github": ("/user", None, {}),
    "notion": ("/v1/users/me", None, {"Notion-Version": "2026-03-11"}),
    "gemini": ("/v1beta/models", None, {}),
}
for name in sys.argv[1:] or TRY:
    print(f"\n== {name}")
    out = subprocess.run(["sprite-env", "connectors", "find", name], capture_output=True, text=True)
    try:
        found = json.loads(out.stdout)
        print(found.get("match"), "\n", (found.get("connector") or {}).get("usage_snippet", ""))
    except ValueError:
        print(out.stdout or out.stderr)
    if name in TRY:
        path, body, headers = TRY[name]
        try:
            print("answers:", len(call(name, path, body, headers)), "bytes from", path)
        except GatewayError as e:
            print("does not answer:", e)
