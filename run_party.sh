#!/bin/sh
# Runs on the host Sprite. Usage: sh run_party.sh santa [--hand-written]
cd "$(dirname "$0")" || exit 1
export GUESTS='{"github":"http://facts--party-github.sprite.internal","calendar":"http://facts--party-calendar.sprite.internal","notion":"http://127.0.0.1:8090"}'
who="${1:-santa}"
[ $# -gt 0 ] && shift
exec python3 host/run_party.py --who "$who" "$@"
