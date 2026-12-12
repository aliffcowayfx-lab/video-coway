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

# Video Dryer Coway — "Ada 4 Mod"

A 44-second vertical explainer (1080×1920, 30 fps) for the dryer modes **Cupboard**, **Wearable**,
**Easy Iron** and **Anti-Wrinkle**. Text-driven motion graphics with music and SFX, no voiceover.

| File | What it is |
|---|---|
| `output/dryer-4-mod.mp4` | Final video: on-screen text + music + sound effects |
| `output/dryer-4-mod-cover.jpg` | Cover frame |
| `video/dryer_skrip.md` | Voiceover script timed to each scene, for recording your own voice |

- `video/dryer_render.py`: scenes (hook, overview, one scene per mode with an animated illustration,
  dryness meter and two key points, summary, CTA). Times are in `T_*` and `K_*` at the top; mode text is in `MODES`.
- `video/dryer_sound.py`: upbeat music bed and SFX (whooshes, pops, iron steam, drum rumble), all synthesised.

Rebuild: `./build_dryer.sh` · Preview one frame: `python3 video/dryer_render.py --still 9.5 frame.png`
