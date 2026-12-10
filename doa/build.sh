#!/usr/bin/env bash
# Build the doa video from doa/assets/voiceover.mp3: sound -> frames -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 doa/sound.py
python3 doa/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
O=doa/output
ff -i $O/_video_only.mp4 -c:v libx264 -preset slow -crf 19 -maxrate 8M -bufsize 16M -pix_fmt yuv420p $O/_video_enc.mp4
mux() {  # $1 audio wav (already at -14 LUFS), $2 output
  ff -i $O/_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy -ar 48000 -c:a aac -b:a 256k \
     -movflags +faststart -shortest "$2"
}
mux $O/_mix.wav   $O/doa-malam-jumaat-1-rejab.mp4               # voice + ambience + effects
mux $O/_voice.wav $O/doa-malam-jumaat-1-rejab_suara-sahaja.mp4  # voice only
ff -ss 6.4 -i $O/doa-malam-jumaat-1-rejab.mp4 -frames:v 1 -q:v 2 $O/cover.jpg
rm -f $O/_video_only.mp4 $O/_video_enc.mp4 $O/_mix.wav $O/_voice.wav
ls -lh $O/
