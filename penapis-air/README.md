# Video Penapis Air Coway: "Jom Tukar" (lakaran / whiteboard)

A 41-second vertical (9:16, 1080×1920, 30 fps) whiteboard-style animation for TikTok, Reels and
Shorts. A hand with a marker draws every icon, writes every word and sketches the product photos
in time with the voiceover. The style follows the inspiration video: paper background,
hand-drawn line icons, handwritten text in blue, green and red, and captions in a light-blue pill.

## Output
| File | What it is |
|---|---|
| `output/penapis-air-jom-tukar.mp4` | Final video: voice + light music + marker sound |
| `output/penapis-air-jom-tukar_suara-sahaja.mp4` | Same video, voice only (add a trending sound in the app) |
| `output/cover.jpg` | Cover image (the Jom Tukar promo board) |

## Inputs (`assets/`)
- `voiceover.mp3`: the voiceover
- `penapis-air-lama.jpg`: old filter ("brand lain"), cut out from its dark background
- `penapis-coway-hitam.png`, `penapis-coway-putih.jpg`: the new Coway filters

## How it is made
- **Captions** (`video/captions.json`): the voiceover was transcribed with Whisper for the time of
  every word, then corrected by hand ("sinki", "Coway", "Aliff").
- **Animation** (`video/render.py`): the storyboard is in `scenes()`. Each item has a start and end
  time in seconds: `S(...)` draws a line icon stroke by stroke, `T(...)` writes text,
  `Sketch(...)` draws a pencil sketch of a photo row by row and then fades in its colour.
  The hand follows the pen tip and leaves the frame when nothing is being drawn.
- **Hand** (`video/hand.py`): an illustrated hand holding a marker, drawn in code.
- **Sound** (`video/sound.py`): marker scribble sound that follows the pen speed, plus a soft
  synthesised music bed ducked under the voice (no copyrighted audio).

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH
./build.sh
```
Preview one frame: `python3 video/render.py --still 33.0 frame.png`.
To change a word, a time or a drawing, edit `scenes()` in `video/render.py`.

Fonts: Kalam (handwriting) and Poppins (captions), SIL Open Font License, from Google Fonts,
in `../video/fonts/`.
