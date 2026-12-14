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

# Video Washer Dryer Coway — "Kira Duit Dobi"

A 37-second vertical (1080×1920, 30 fps) animated video built from `assets/washer-dryer-voiceover.mp3`.
It works out what a family with many children spends at the laundrette each month and compares it with
the monthly package.

## Output
| File | What it is |
|---|---|
| `output/washer-dryer-kira-duit.mp4` | Final video: voice + music + sound effects |
| `output/washer-dryer-kira-duit_suara-sahaja.mp4` | Same video, voice only |
| `output/washer-dryer-thumbnail-tiktok.jpg` | Designed TikTok cover |

## How it is made
- **Captions** (`video/washer_captions.json`): word times from Whisper, corrected by hand.
- **Animation** (`video/washer.py`): 9 scenes (calculator, laundrette, children and week, RM144 total,
  fuel and time, washer reveal with RM89 sticker, house, bar comparison, CTA). It reuses the drawing helpers
  in `video/render.py`.
- **Sound** (`video/washer_sound.py`): calculator keys, coins, clock ticks, whooshes and an upbeat bed,
  all synthesised with the generators in `video/sound.py`.

## Rebuild
```bash
./build-washer.sh
```
To change a number on screen, edit the matching `s_*` function in `video/washer.py`
(for example `RM89` in `s_washer`, `RM144` in `s_kira`). Preview one frame:
`python3 video/washer.py --still 23.5 frame.png`.
