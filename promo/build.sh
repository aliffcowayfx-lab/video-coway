#!/usr/bin/env bash
# Build the promo from promo/assets/: cut-outs -> sound -> frames -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")"
python3 src/cutout.py
python3 src/sound.py
python3 src/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_video_only.mp4 -c:v libx264 -preset slow -crf 19 -maxrate 8M -bufsize 16M -pix_fmt yuv420p \
   output/_video_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_mix.wav output/coway-jom-trade-in.mp4               # voice + music + SFX
mux output/_voice.wav output/coway-jom-trade-in_suara-sahaja.mp4  # voice only
ff -ss 24.95 -i output/coway-jom-trade-in.mp4 -frames:v 1 -q:v 2 output/cover.jpg
rm -f output/_video_only.mp4 output/_video_enc.mp4 output/_mix.wav output/_voice.wav
ls -lh output/
