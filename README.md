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

---

# Video Aircon Coway Inverter — "Bil Naik, Anak Tak Boleh Tidur"

A 63-second vertical (9:16, 1080×1920, 30 fps) high-energy ("gempak") ad, cut to the
ElevenLabs voiceover in `aircon/assets/voiceover.mp3` and the two product photos
(`aircon-putih.jpg`, `aircon-hitam.png`).

| File | What it is |
|---|---|
| `output/aircon-coway-gempak.mp4` | Final video: voice + 120 BPM music + sound effects |
| `output/aircon-coway-gempak_suara-sahaja.mp4` | Same video, voice only |
| `output/aircon-coway-cover.jpg` | Cover frame (the "COWAY" reveal) |

- **Timing** (`aircon/timeline.py`): one shared table of scene cuts, camera hits, flashes and the
  music's beat grid, so picture and sound hit together. Captions (`aircon/captions.json`) are
  Whisper word timings, corrected by hand (e.g. "Coway", "terus", "Suruhanjaya Tenaga").
- **Story arc**: hot, red and tense for the problem (bill, 2 a.m., fan on 3, crying child, tired
  parents) → a snare-roll build and letterbox squeeze on "Sebab tu saya nak perkenalkan" →
  a white flash and ice burst as the music drops on "aircon COWAY" → cool blue for the features,
  RM100 price and the calm night → a final hit on "KEPERLUAN".
- **Sound** (`aircon/sound.py`): kick, clap, hats, snare rolls, pumping bass, supersaw drop,
  fan whirr, alarm, star chimes and coin clinks, all synthesised from code and ducked under the voice.

Rebuild: `./aircon/build.sh` (same requirements as above). Preview one frame:
`python3 aircon/render.py --still 35.9 frame.png`.

Fonts: Anton and Poppins (SIL Open Font License, from Google Fonts).
