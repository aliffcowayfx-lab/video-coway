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

# Video Ceramah "Buat Baik, Biar Allah Yang Balas"

A 56-second vertical (9:16, 1080×1920, 30 fps) motion-graphics video for TikTok, Reels and Shorts,
built from the ceramah audio `assets/ceramah-buat-baik.mp3` (Kelantan dialect, ~54 s).

## Output
| File | What it is |
|---|---|
| `output/ceramah-buat-baik.mp4` | Final video: talk + music bed + sound effects |
| `output/ceramah-buat-baik_suara-sahaja.mp4` | Same video, talk only |
| `output/ceramah-buat-baik_cover.jpg` | Cover frame ("JANJI TUHAN") |

## How it is made
- **Captions** (`ceramah/captions.json`): transcribed with Whisper (two model sizes, word timings
  averaged), then corrected by hand from Kelantan dialect. The word being spoken is highlighted.
- **Animation** (`ceramah/render.py`): 13 kinetic-typography scenes drawn with Skia, each timed to
  the words: the heart cracks on "sakit hati", the stamp lands on "tak bayar", "TAK!" slams on the
  word, light comes back down on "boleh balik", chains lock on "tersangkut", the world joins hands
  on "dunia aman damai". The background is an Islamic 8-point star lattice whose glow follows the
  speaker's voice and the music beat.
- **Sound** (`ceramah/sound.py`): a 92 BPM frame-drum and pad bed in a Hijaz flavour, with whooshes,
  impacts, stamps, chain clanks and shimmers on the key words, all synthesised from code and ducked
  under the voice.

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH
./build-ceramah.sh
```
To change a caption, edit `ceramah/captions.json`. Scene times are in `SCENES` in `ceramah/render.py`.
Preview frames: `python3 ceramah/render.py --still 29.6 a.png 45.9 b.png`.
