# Video Promo Automatic Water Booster Pump

A 46-second vertical (9:16, 1080×1920, 30 fps) promo video for TikTok, Reels and Shorts, built from the
three product photos and the installation video in `assets/`.

## Output
| File | What it is |
|---|---|
| `output/booster-pump-promo.mp4` | Final video: beat + sound effects + the real sound from the installation clips |
| `output/booster-pump-promo_tanpa-muzik.mp4` | Same video without music (add your own trending sound in the app) |
| `output/cover.jpg` | Cover frame |

## Storyboard (125 BPM, every cut lands on the beat)
| Time | Scene |
|---|---|
| 0.0 – 3.8 | Hook: "AIR PAIP LEMAH?" / "MANDI TAK PUAS?" with a dripping tap |
| 3.8 – 7.7 | "MASALAH SELESAI!" + the pump + "AUTOMATIC WATER BOOSTER PUMP" |
| 7.7 – 19.2 | Real installation video, 4 clips: easy to install, auto mode, manual mode, auto stop |
| 19.2 – 28.8 | 4 features: copper pump head, stainless steel body, automatic flow switch, overheating protection |
| 28.8 – 36.5 | 3 models 210W / 280W / 380W with flow, head and current |
| 36.5 – 40.3 | In the box: flow switch, joint, gasket |
| 40.3 – 46.1 | CTA: "AIR LAJU, MANDI PUAS!" + "ORDER SEKARANG!" |

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH (skia needs libegl1)
./build.sh
```
Text and timing: captions of the clips are in `src/timeline.py` (`CLIPS`), scenes in `src/render.py`.
Preview one frame: `python3 src/render.py --still 5.0 frame.png`.
Music and effects are synthesised in `src/sound.py` (no copyrighted audio).
