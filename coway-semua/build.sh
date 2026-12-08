#!/usr/bin/env bash
# Build the "semua produk Coway" video: cutouts -> sound -> frames -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build output
python3 prep.py
python3 sound.py
python3 render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i build/_video_only.mp4 -c:v libx264 -preset slow -crf 19 -maxrate 8M -bufsize 16M -pix_fmt yuv420p \
   build/_video_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i build/_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux build/_mix.wav     output/coway-semua-produk.mp4               # voice + music + SFX
mux build/_nomusic.wav output/coway-semua-produk_tanpa-muzik.mp4   # voice + SFX only
ff -ss 30.8 -i output/coway-semua-produk.mp4 -frames:v 1 -q:v 2 output/cover.jpg
ls -lh output/
