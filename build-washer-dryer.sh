#!/usr/bin/env bash
# Build the washer-dryer video from assets/washer-dryer/: cutout -> sound -> frames -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")"
D=video/washer_dryer
python3 $D/wd_cutout.py assets/washer-dryer/washer-dryer-coway.jpg $D/washer_cutout.png
python3 $D/wd_sound.py
python3 $D/wd_render.py
ff() { ffmpeg -loglevel error -y "$@"; }
ff -i output/_wd_video_only.mp4 -c:v libx264 -preset slow -crf 20 -maxrate 6M -bufsize 12M -pix_fmt yuv420p \
   output/_wd_video_enc.mp4
mux() {  # $1 audio wav, $2 output. Mastered loud (-12 LUFS) so the voice is clear on phone speakers.
  ff -i output/_wd_video_enc.mp4 -i "$1" -map 0:v -map 1:a -c:v copy \
     -af "loudnorm=I=-12:TP=-1.0:LRA=9" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest "$2"
}
mux output/_wd_mix.wav output/washer-dryer-baju-sekolah.mp4                # voice + music + SFX
mux output/_wd_voice.wav output/washer-dryer-baju-sekolah_suara-sahaja.mp4  # voice only
python3 $D/wd_thumbnail.py   # designed TikTok cover
ff -ss 33.6 -i output/washer-dryer-baju-sekolah.mp4 -frames:v 1 -q:v 2 output/cover-washer-dryer.jpg
rm -f output/_wd_video_only.mp4 output/_wd_video_enc.mp4 output/_wd_mix.wav output/_wd_voice.wav
ls -lh output/
