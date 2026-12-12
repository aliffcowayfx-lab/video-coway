# Video Peti Sejuk Coway Side-by-Side 715L

A 48-second vertical (9:16, 1080×1920, 30 fps) animated product video for TikTok, Reels and Shorts,
built from `assets/voiceover.mp3` (ElevenLabs voice) and `assets/peti-sejuk-coway.png`.

## Output
| File | What it is |
|---|---|
| `output/peti-sejuk-coway-715l.mp4` | Final video: voice + music + sound effects |
| `output/peti-sejuk-coway-715l_suara-sahaja.mp4` | Same video, voice only (add your own trending sound in the app) |
| `output/thumbnail-tiktok.jpg` | Designed TikTok cover (key text inside the 3:4 profile-grid crop) |

## Scenes (timed to the voice)
| Time | Voice | On screen |
|---|---|---|
| 0–3.3 | Nak peti sejuk besar yang jimat dan mudah dijaga? | Fridge grows on "besar", JIMAT / MUDAH DIJAGA stickers |
| 3.3–7.4 | Kenali, Coway Side-by-Side Refrigerator 715 liter | Reveal with light sweep, 715L badge counts up |
| 7.4–11.7 | Kapasiti 715 liter, muat untuk satu keluarga | Fridge fills up, 715 counter, family icons |
| 11.7–18.3 | 6 zone storan … kawalan kelembapan … sayur dan buah … segar | 6 zones light up, humidity drawer, produce flies in and lines up on "tersusun" |
| 18.3–23.5 | Double inverter … jimat … senyap | Gears, energy gauge drops to green, sound waves go quiet |
| 23.5–29.5 | Penapis penyah bau … 98.4% bau hanyir | Smell lines sucked into the filter, 98.4% counter, BAU HANYIR stamp |
| 29.5–33.8 | Dual hygiene system … peti sejuk dan freezer | Two shields, germs burst |
| 33.8–39.4 | Coway Heart Service … Cody … tukar penapis secara berkala | Heart badge, Cody walks in and swaps the filter, repeating calendar |
| 39.4–41.6 | Awak tak perlu risau soal penjagaan | Relaxed face, check mark |
| 41.6–48.5 | Berminat? Mesej saya sekarang. Hadiah misteri … | CTA button, mystery gift opens, confetti |

## How it is made
Same pipeline as the massage-chair video in the repository root (fonts are shared from `../video/fonts`):
- **Captions** (`video/captions.json`): Whisper word timings, corrected by hand
  (Coway, Cody, hanyir, 98.4%). Each word highlights as it is spoken; from 41.6 s the CTA graphics carry the words.
- **Animation** (`video/render.py`): motion-graphics scenes drawn with Skia; scene times are in `SCENES`.
- **Sound** (`video/sound.py`): synthesised music bed (112 bpm) and effects, ducked under the voice. No third-party audio.

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH
./build.sh
```
Preview one frame: `python3 video/render.py --still 27.0 frame.png`.
