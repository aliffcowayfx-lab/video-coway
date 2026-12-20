#!/usr/bin/env bash
# Build the toy shopping-cart promo: music/SFX -> frames -> output/troli-mainan-promo.mp4
set -euo pipefail
cd "$(dirname "$0")"
python3 sound.py
python3 render.py
ffmpeg -loglevel error -y -ss 16.7 -i output/troli-mainan-promo.mp4 -frames:v 1 -q:v 2 output/cover.jpg
rm -f output/_mix.wav
ls -lh output/
