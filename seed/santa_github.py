"""Make Santa's two repos in seed/out with backdated commits. Nothing is uploaded.

  python seed/santa_github.py
"""
import os
import shutil
import subprocess
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"
REPOS = {
    "sleigh-v2": [
        ("2026-11-20T16:05:00+02:00", "add seatbelts (elves complained)", {"README.md": "# Sleigh v2\n\nFaster. Quieter. Now with seatbelts.\n", "sleigh.txt": "seatbelts: 9\n"}),
        ("2026-12-02T03:12:00+02:00", "final final", {"sleigh.txt": "seatbelts: 9\nbells: yes\n# TODO: brakes\n"}),
    ],
    "santa-diet": [("2026-01-02T11:40:00+02:00", "add cookies", {"allowed.txt": "carrots\ncookies\n"})],
}


def git(folder, *args, **env):
    subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, env={**os.environ, **env})


for name, commits in REPOS.items():
    folder = OUT / name
    if folder.exists():
        raise SystemExit(f"{folder} already exists. Delete it first to start again.")
    folder.mkdir(parents=True)
    git(folder, "init", "-b", "main")
    for when, message, files in commits:
        for f, text in files.items():
            (folder / f).write_text(text, encoding="utf-8", newline="\n")
        git(folder, "add", ".")
        git(folder, "-c", "user.name=Santa (staged)", "-c", "user.email=santa@example.com", "-c", "commit.gpgsign=false",
            "commit", "-m", message, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    print(f"Made {folder}")
