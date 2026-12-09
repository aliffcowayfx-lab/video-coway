#!/usr/bin/env bash
# Build the "Buat Baik" ceramah video from assets/ceramah-buat-baik.mp3: sound -> frames -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")"
python3 ceramah/sound.py
python3 ceramah/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_ceramah_video.mp4 -c:v libx264 -preset slow -crf 20 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
   output/_ceramah_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_ceramah_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_ceramah_mix.wav   output/ceramah-buat-baik.mp4               # voice + music + SFX
mux output/_ceramah_voice.wav output/ceramah-buat-baik_suara-sahaja.mp4  # voice only
ff -ss 29.6 -i output/ceramah-buat-baik.mp4 -frames:v 1 -q:v 2 output/ceramah-buat-baik_cover.jpg
rm -f output/_ceramah_video.mp4 output/_ceramah_enc.mp4 output/_ceramah_mix.wav output/_ceramah_voice.wav
ls -lh output/ceramah-*
