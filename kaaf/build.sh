#!/usr/bin/env bash
# Build the Kaaf Shopee Video promo: cutout -> sound -> frames -> final MP4 + cover.
set -euo pipefail
cd "$(dirname "$0")"
python3 video/cutout.py
python3 video/sound.py
python3 video/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_video_only.mp4 -i output/_mix.wav -map 0:v -map 1:a \
   -c:v libx264 -preset slow -crf 19 -maxrate 8M -bufsize 16M -pix_fmt yuv420p \
   -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest \
   output/kaaf-shopee-video.mp4
# video without sound (to add a trending sound inside the app)
ff -i output/_video_only.mp4 -c:v libx264 -preset slow -crf 19 -pix_fmt yuv420p -movflags +faststart \
   output/kaaf-shopee-video_tanpa-audio.mp4
python3 video/render.py --still 18.6 output/cover.jpg
rm -f output/_video_only.mp4 output/_mix.wav
ls -lh output/
