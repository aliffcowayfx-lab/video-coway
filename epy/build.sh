#!/usr/bin/env bash
# Rebuild everything from source/: cutout -> mouths -> sound + lip-sync -> HTML -> MP4.
set -euo pipefail
cd "$(dirname "$0")"
A=project/assets
python3 tools/cutout.py source/epy.png $A/epy-cutout.png
python3 tools/mouths.py source/epy.png $A
python3 - <<'PY'
from PIL import Image
ims = [Image.open(f"project/assets/mouth-{n}.png") for n in ("half", "open", "wide")]
w, h = ims[0].size; s = Image.new("RGBA", (w, h * 3))
for i, im in enumerate(ims): s.paste(im, (0, i * h))
s.save("project/assets/mouth-sprite.png", optimize=True)
PY
rm -f $A/mouth-half.png $A/mouth-open.png $A/mouth-wide.png
python3 tools/sound.py $A/voice-epy.mp3 $A
python3 tools/build_html.py
cd project
npx hyperframes check
npx hyperframes render -q high -w 4 -o ../out/epy-coway-last-call-rm20.mp4
ffmpeg -loglevel error -y -ss 24.0 -i ../out/epy-coway-last-call-rm20.mp4 -frames:v 1 -q:v 2 ../out/cover.jpg
