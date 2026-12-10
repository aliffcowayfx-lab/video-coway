#!/usr/bin/env bash
# Build the video from assets/: sound -> frames -> final MP4s.
#   SIGN_NAME="Nama" ./build.sh    # optional: the name said at the end ("Saya, ___ Coway.")
set -euo pipefail
cd "$(dirname "$0")"
python3 video/sound.py
python3 video/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_video_only.mp4 -c:v libx264 -preset slow -crf 19 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
   output/_video_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_mix.wav output/dua-cerita-dua-ruang.mp4                 # voice + music + SFX
mux output/_voice.wav output/dua-cerita-dua-ruang_suara-sahaja.mp4  # voice only
python3 video/render.py --still 96.9 output/cover.jpg
rm -f output/_video_only.mp4 output/_video_enc.mp4 output/_mix.wav output/_voice.wav
ls -lh output/
