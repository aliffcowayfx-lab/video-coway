#!/usr/bin/env bash
# Build the Coway aircon video from aircon/assets/: cutouts -> sound -> frames -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 aircon/cutout.py
python3 aircon/sound.py
python3 aircon/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_ac_video_only.mp4 -c:v libx264 -preset slow -crf 20 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
   output/_ac_video_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_ac_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_ac_mix.wav   output/aircon-coway-gempak.mp4              # voice + music + SFX
mux output/_ac_voice.wav output/aircon-coway-gempak_suara-sahaja.mp4  # voice only
ff -ss 35.9 -i output/aircon-coway-gempak.mp4 -frames:v 1 -q:v 2 output/aircon-coway-cover.jpg
rm -f output/_ac_video_only.mp4 output/_ac_video_enc.mp4 output/_ac_mix.wav output/_ac_voice.wav
ls -lh output/aircon-coway-*
