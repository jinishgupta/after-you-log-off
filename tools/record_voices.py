"""Record the acted voices for Santa's party on this computer, before anything is on Fly.

  python tools/record_voices.py

It asks for your Gemini key without showing it. The key is used for this run only and never saved.
"""
import getpass
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
key = os.environ.get("GEMINI_API_KEY") or getpass.getpass("Paste your Gemini key (nothing will appear), then press Enter: ").strip()
if not key:
    raise SystemExit("No key entered. Get a free one at https://aistudio.google.com/apikey")
sys.exit(subprocess.run([sys.executable, str(ROOT / "host/run_party.py"), "--who", "santa", "--facts",
                         str(ROOT / "fixtures/facts.json"), "--hand-written"], env={**os.environ, "GEMINI_API_KEY": key}).returncode)
