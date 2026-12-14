#!/usr/bin/env bash
# Build the washer dryer "kira duit dobi" video: sound -> frames -> final MP4s -> thumbnail.
set -euo pipefail
cd "$(dirname "$0")"
python3 video/washer_sound.py
python3 video/washer.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_wd_video_only.mp4 -c:v libx264 -preset slow -crf 20 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
   output/_wd_video_enc.mp4
mux() {  # $1 audio wav, $2 output
  ff -i output/_wd_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_wd_mix.wav output/washer-dryer-kira-duit.mp4               # voice + music + SFX
mux output/_wd_voice.wav output/washer-dryer-kira-duit_suara-sahaja.mp4  # voice only
python3 video/washer_thumbnail.py
rm -f output/_wd_video_only.mp4 output/_wd_video_enc.mp4 output/_wd_mix.wav output/_wd_voice.wav
ls -lh output/washer-dryer-*
