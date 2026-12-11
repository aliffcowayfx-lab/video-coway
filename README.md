# Video Kerusi Urut Coway — "Cerita Ayah"

A 60-second vertical (9:16, 1080×1920, 30 fps) animated video for TikTok, Reels and Shorts,
built entirely from `assets/voiceover.mp3` and `assets/kerusi-urut-coway.jpg`.

## Output
| File | What it is |
|---|---|
| `output/kerusi-urut-cerita-ayah.mp4` | Final video: voice + music + sound effects |
| `output/kerusi-urut-cerita-ayah_suara-sahaja.mp4` | Same video, voice only (add your own trending sound in the app) |
| `output/thumbnail-tiktok.jpg` | Designed TikTok cover (key text inside the 3:4 profile-grid crop) |
| `output/cover.jpg` | Plain frame from the video |

## How it is made
- **Captions** (`video/captions.json`): the voiceover was transcribed with Whisper to get
  the time of every word, then corrected by hand. Captions highlight each word as it is spoken.
- **Animation** (`video/render.py`): 12 motion-graphics scenes drawn with Skia, each timed
  to the words (e.g. the stamp lands on "sebenar", the eyes close on "pejam", the heart
  fills on "sikit-sikit"). The background glow and particles react to the loudness of the voice.
- **Sound** (`video/sound.py`): whooshes, impacts, coin clinks, clock ticks, heartbeats and a
  soft music bed, all synthesised from code (no copyrighted audio) and ducked under the voice.

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH
./build.sh
```
To change a caption, edit `video/captions.json`. To change timing or a scene, edit the
matching `s_*` function in `video/render.py` (scene times are in `SCENES`).
Preview one frame: `python3 video/render.py --still 30.9 frame.png`.

Fonts: Anton and Poppins (SIL Open Font License, from Google Fonts).

---

# Video Papan Putih — "Brand O vs Coway: Beli Tunai atau Sewa Beli?"

A 131-second vertical (9:16, 1080×1920, 30 fps) hand-drawn whiteboard explainer, in the style of
the sample video but on a colourful board, built from `assets/papan/voiceover.mp3` and the two chair
photos in `assets/papan/`. The code is in `papan/`.

## Output
| File | What it is |
|---|---|
| `output/kerusi-urut-brand-o-vs-coway.mp4` | Final video: voice + music + sound effects |
| `output/kerusi-urut-brand-o-vs-coway_suara-sahaja.mp4` | Same video, voice only (add your own trending sound in the app) |
| `output/thumbnail-brand-o-vs-coway.jpg` | Designed TikTok cover (key text inside the 3:4 profile-grid crop) |

## How it is made
- **One big board, 12 pages**: every page has its own pastel colour (peach, lilac, mint, sky, butter,
  pink…), blended into each other, with a dot grid and floating doodles. The camera pans from page to
  page as the voice moves on, and at the end pulls back to show the whole board with a "DM" call to action.
- **Hand + marker**: a drawn hand writes every word and draws every icon; the pen tip follows the
  stroke being drawn, lifts between strokes and moves aside in pauses. The ink colour follows the pen.
- **Sync**: the voiceover was transcribed with Whisper for the time of every word (`papan/whisper_raw.json`),
  cleaned by `papan/make_captions.py` into `papan/captions.json`. Every element in `papan/timeline.py` is
  placed with `W("word", time)`, so it starts on the word it illustrates. Captions highlight each word as spoken.
- **Sound** (`papan/sound.py`): marker scribbles for every stroke, pops and tape for photos, ka-ching for
  prices, ding for ticks, buzz for cross-outs, stamp thuds, sparkles, whooshes on every pan, and an upbeat
  ukulele-style music bed ducked under the voice. All synthesised from code and **placed from the same
  timeline the animation is drawn from**, so each sound lands on the frame where it is seen.

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH (skia needs libegl1)
./papan/build.sh
```
Change a text or icon: edit its line in `papan/timeline.py`. Preview: `python3 papan/render.py --still 28.9 a.png`
or a contact sheet `python3 papan/render.py --sheet 20 40 sheet.jpg`.
Fonts: Kalam, Caveat Brush and Poppins (SIL Open Font License, from Google Fonts).
