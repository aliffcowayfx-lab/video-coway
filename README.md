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

# Video Washer Dryer Coway — "Baju Sekolah Tak Kering"

An 80-second vertical video (9:16, 1080×1920, 30 fps) for the Coway washer dryer
(wash 12 kg, dry 9 kg), built from `assets/washer-dryer/voiceover.mp3` (ElevenLabs) and
`assets/washer-dryer/washer-dryer-coway.jpg`. Script: `skrip/washer-dryer-musim-hujan.md`.

| File | What it is |
|---|---|
| `output/washer-dryer-baju-sekolah.mp4` | Final video: voice + music + rain + sound effects |
| `output/washer-dryer-baju-sekolah_suara-sahaja.mp4` | Same video, voice only |
| `output/thumbnail-washer-dryer.jpg` | Designed TikTok cover |
| `output/cover-washer-dryer.jpg` | Plain frame from the video |

- Captions: `video/washer_dryer/wd_captions.json` (Whisper word timings, spelling corrected by hand).
- Scenes: `video/washer_dryer/wd_render.py` (18 scenes; drawing helpers are imported from `video/render.py`).
- Sound: `video/washer_dryer/wd_sound.py`. The voice is compressed and the music sits lower than in
  the first video, and the final mix is mastered to -12 LUFS so the voice is loud and clear.

Rebuild: `./build-washer-dryer.sh`. Preview one frame:
`python3 video/washer_dryer/wd_render.py --still 33.6 frame.png`.
