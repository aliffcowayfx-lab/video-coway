#!/usr/bin/env bash
# Build the dryer-modes explainer: sound -> frames -> final MP4s + cover.
set -euo pipefail
cd "$(dirname "$0")"
python3 video/dryer_sound.py
python3 video/dryer_render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_dryer_video_only.mp4 -c:v libx264 -preset slow -crf 20 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
   output/_dryer_video_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_dryer_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_dryer_mix.wav output/dryer-4-mod.mp4                  # voice + music + SFX
mux output/_dryer_voice.wav output/dryer-4-mod_suara-sahaja.mp4   # voice only
python3 video/dryer_thumbnail.py   # designed TikTok cover
python3 video/dryer_render.py --still 2.6 output/dryer-4-mod-cover.jpg
rm -f output/_dryer_video_only.mp4 output/_dryer_video_enc.mp4 output/_dryer_mix.wav output/_dryer_voice.wav
ls -lh output/dryer-*
