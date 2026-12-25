#!/usr/bin/env bash
# Build the Coway Multi Door 551L animation: frames + sound (in parallel) -> MP4 + cover.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p output
python3 video/peti_sejuk_sound.py & snd=$!
python3 video/peti_sejuk.py
wait "$snd"
OUT=output/peti-sejuk-multidoor-551l.mp4
ffmpeg -loglevel error -y -i output/_video_only.mp4 -i output/_mix_peti.wav -map 0:v -map 1:a \
  -c:v libx264 -preset fast -crf 20 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT"
ffmpeg -loglevel error -y -ss 2.2 -i "$OUT" -frames:v 1 -q:v 2 output/peti-sejuk-cover.jpg
rm -f output/_video_only.mp4 output/_mix_peti.wav
ls -lh "$OUT"
