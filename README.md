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

# Video Perfume — "Hawas Kobra" (30 saat)

A 30-second vertical (1080×1920, 30 fps) animated review of Rasasi Hawas Kobra, built from
`assets/hawas-kobra-botol.jpg` (the bottle photo). All files are in `hawas-kobra/`.

| File | What it is |
|---|---|
| `hawas-kobra/SKRIP.md` | Voiceover script + ElevenLabs settings |
| `output/hawas-kobra_draf-tanpa-suara.mp4` | Draft: music + SFX, timed to an estimated read of the script |
| `output/hawas-kobra.mp4` | Final (after the voiceover is added): voice + music + SFX |
| `output/hawas-kobra_suara-sahaja.mp4` | Final, voice only |

Scenes: hook (price tag crossed out, coins) → bottle reveal with a cobra → top / heart / base
notes, each ingredient popping in on its word → "bersih, kemas, tak pening" → hot weather and
office / class / dating → 10-hour ring → DM / link in bio.

## Add the voiceover
1. Generate the script in ElevenLabs and save the MP3 as `assets/hawas-kobra-voice.mp3`.
2. `pip install skia-python numpy pillow scipy faster-whisper` (plus ffmpeg), then `./hawas-kobra/build.sh`.

`align.py` takes every word's time from the voice (Whisper, matched back to the script's spelling),
and every scene, caption and sound effect is keyed to those words, so the video follows the voice.
Without the MP3, `build.sh` makes the draft from `captions_draft.py`'s estimated timings.
Preview one frame: `python3 hawas-kobra/render.py --still 8.5 frame.png`.
