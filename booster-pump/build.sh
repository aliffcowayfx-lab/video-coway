#!/usr/bin/env bash
# Build the booster-pump promo: cutouts -> footage frames -> sound -> animation -> final MP4s.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build output
python3 src/prep.py
python3 - <<'EOF'
import os, subprocess, sys
sys.path.insert(0, "src")
from timeline import CLIP_T, FPS
for i, (st, en, src) in enumerate(CLIP_T):
    d = f"build/clip{i}"
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        os.remove(os.path.join(d, f))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(src), "-i", "assets/video-pemasangan.mp4",
                    "-t", str(en - st + 0.1), "-vf",
                    f"fps={FPS},scale=1080:1920:flags=lanczos,eq=contrast=1.08:saturation=1.15:brightness=0.02",
                    "-q:v", "3", f"{d}/%04d.jpg"], check=True)
EOF
python3 src/sound.py
python3 src/render.py
ff() { ffmpeg -loglevel error -y "$@"; }
mux() {  # $1 audio wav, $2 output
  ff -i build/video_only.mp4 -i "$1" -map 0:v -map 1:a -c:v libx264 -preset slow -crf 19 -maxrate 8M \
     -bufsize 16M -pix_fmt yuv420p -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k \
     -movflags +faststart -shortest "$2"
}
mux build/mix.wav output/booster-pump-promo.mp4              # music + SFX + real sound
mux build/nomusic.wav output/booster-pump-promo_tanpa-muzik.mp4  # add your own trending sound
ff -ss 4.9 -i output/booster-pump-promo.mp4 -frames:v 1 -q:v 2 output/cover.jpg
ls -lh output/
