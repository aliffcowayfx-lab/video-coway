#!/usr/bin/env bash
# Build the video from assets/: cutout -> sound -> frames -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")"
python3 video/cutout.py assets/kerusi-urut-coway.jpg video/chair_cutout.png
python3 video/sound.py
python3 video/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_video_only.mp4 -c:v libx264 -preset slow -crf 20 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
   output/_video_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_mix.wav output/kerusi-urut-cerita-ayah.mp4              # voice + music + SFX
mux output/_voice.wav output/kerusi-urut-cerita-ayah_suara-sahaja.mp4  # voice only
python3 video/thumbnail.py   # designed TikTok cover
# cover image (plain frame from the video)
ff -ss 30.9 -i output/kerusi-urut-cerita-ayah.mp4 -frames:v 1 -q:v 2 output/cover.jpg
rm -f output/_video_only.mp4 output/_video_enc.mp4 output/_mix.wav output/_voice.wav
ls -lh output/
