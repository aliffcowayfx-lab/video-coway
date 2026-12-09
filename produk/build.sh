#!/usr/bin/env bash
# Build the product-range video from assets/: stickers -> sound -> frames -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")"
python3 video/prep.py
python3 video/sound.py
python3 video/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_video_only.mp4 -c:v libx264 -preset slow -crf 20 -maxrate 8M -bufsize 16M -pix_fmt yuv420p \
   output/_video_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_mix.wav output/coway-semua-produk.mp4                 # voice + beat + SFX
mux output/_voice.wav output/coway-semua-produk_suara-sahaja.mp4  # voice only
python3 video/thumbnail.py
rm -f output/_video_only.mp4 output/_video_enc.mp4 output/_mix.wav output/_voice.wav
ls -lh output/
