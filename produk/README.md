# Video Semua Produk Coway — "Rumah Selesa Bermula Hari Ni"

A 60-second vertical (9:16, 1080×1920, 30 fps) animated promo for TikTok, Reels and Shorts,
made from the voiceover and the 9 product images in the shared Drive folder. The look follows
the folder's sample video: cream paper, halftone dots, neon brush strokes, paint splats, comic
starbursts, RGB-split "sticker" cut-outs and a hand-drawn 12 fps jitter.

## Output
| File | What it is |
|---|---|
| `output/coway-semua-produk.mp4` | Final video: voice + beat + sound effects |
| `output/coway-semua-produk_suara-sahaja.mp4` | Same video, voice only (add a trending sound in the app) |
| `output/thumbnail-tiktok.jpg` | TikTok cover (key content inside the 3:4 profile-grid crop) |

## Each image is shown when the voice says it
| Time | Voice | Image |
|---|---|---|
| 21.1 s | "penapis air" | `penapis-air.png` |
| 22.1 s | "penapis udara" | `penapis-udara.png` |
| 23.0 s | "massage chair" | `kerusi-urut.png` |
| 24.1 s | "peti ais" | `peti-sejuk.png` |
| 25.0 s | "washer dryer" | `washer-dryer.png` |
| 26.0 s | "aircon" | `aircond.png` |
| 26.7 s | "set tilam" | `set-tilam.png` |
| 27.7 s | "outdoor filter" | `outdoor-filter.png` |
| 29.0 s | "semua dalam satu je nama" | all 9 in a grid |
| 31.2 s | "air minum bersih" | `penapis-air.png` |
| 33.0 s | "udara segar" | `penapis-udara-lama.png` |
| 34.1 s | "duduk massage chair" | `kerusi-urut.png` |
| 36.3 s | "tidur pun lena" | `set-tilam.png` |
| 40.6 s | "semua produk Coway cuma RM20" | all 9 orbiting the price |
| 42.9 s | "ya, semua" | rapid montage of all 9 |

The opening (0–18 s, the problems) is drawn: battery draining, dust, muddy tap, smog,
sagging mattress, price arrow.

## How it is made
- **Captions** (`video/captions.json`): the voiceover was transcribed with Whisper for the time of
  every word, then corrected by hand ("lenguh", "paip", "Coway", "penapis"...). `br` marks a line break.
- **Animation** (`video/render.py`): one Skia scene function per line of the voiceover; text stamps,
  splats and product slams land on the exact word. Scene times are in `SCENES` and `PARADE`.
- **Sound** (`video/sound.py`): a 112 BPM beat (kick, clap, 808, plucks) with a break and riser into
  the drop on "Coway" and a snare roll into "RM20", plus whooshes, impacts, pops, ka-ching, alarm and
  ticks, all synthesised in code (no copyrighted audio) and ducked under the voice.

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH
./build.sh
```
The social handle shown on screen is `HANDLE` at the top of `video/render.py`.
Preview frames: `python3 video/render.py --still 21.5 a.png 41.9 b.png`.

Fonts: Anton and Poppins (SIL Open Font License), shared from `../video/fonts`.
