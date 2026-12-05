#!/usr/bin/env bash
# Build the whiteboard video from assets/: hand -> frames -> sound -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")"
python3 video/hand.py
python3 video/render.py
python3 video/sound.py
ff() { ffmpeg -loglevel error -y "$@"; }
mux() {  # $1 audio wav, $2 output
  ff -i output/_video_only.mp4 -i "$1" -map 0:v -map 1:a -c:v libx264 -preset slow -crf 19 -maxrate 8M \
     -bufsize 16M -pix_fmt yuv420p -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k \
     -movflags +faststart -shortest "$2"
}
mux output/_mix.wav   output/penapis-air-jom-tukar.mp4               # voice + music + marker sound
mux output/_voice.wav output/penapis-air-jom-tukar_suara-sahaja.mp4  # voice only
python3 video/render.py --still 35.4 output/_cover.png --nohand   # cover: the promo board, no hand
ff -i output/_cover.png -q:v 2 output/cover.jpg
rm -f output/_video_only.mp4 output/_mix.wav output/_voice.wav output/_pen.json output/_cover.png
ls -lh output/
