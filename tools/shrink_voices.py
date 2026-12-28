"""Make small MP3 copies of the recorded voices, so the party starts quickly on slow connections.

  pip install imageio-ffmpeg
  python tools/shrink_voices.py
"""
import subprocess
from pathlib import Path

import imageio_ffmpeg

takes = list((Path(__file__).resolve().parent.parent / "data/voices").glob("*.wav"))
for take in takes:
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-i", str(take), "-c:a", "libmp3lame",
                    "-b:a", "64k", "-ac", "1", str(take.with_suffix(".mp3"))], check=True)
print(f"{len(takes)} recordings shrunk")
