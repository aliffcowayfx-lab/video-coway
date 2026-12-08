# Video Coway "Semua Produk" — gaya komik / percikan cat

A 60-second vertical (9:16, 1080×1920, 30 fps) animated sales video for TikTok, Reels and Shorts.
The look follows the example clip: cream paper, paint splats, halftone dots, brush strokes and comic
bursts, with fast cuts on the words and graphics that move "on twos" (15 steps a second).

Inputs (`assets/`): the ElevenLabs voiceover and the 8 product photos (penapis air, penapis udara,
massage chair, peti ais, washer dryer, aircond, set tilam, outdoor filter).

## Output
| File | What it is |
|---|---|
| `output/coway-semua-produk.mp4` | Final video: voice + music + sound effects |
| `output/coway-semua-produk_tanpa-muzik.mp4` | Voice + sound effects, no music (add a trending sound in the app) |
| `output/cover.jpg` | Cover frame (all 8 products + "1 JENAMA!") |

## Story (timed to the voiceover)
| Time | Scene |
|---|---|
| 0 – 9 s | Hook: PERNAH TAK? · PENAT GILA! · LENGUH! · BERHABUK?! · "hidup selesa sikit?" |
| 9 – 18 s | The problems: air keruh, udara berat (10 KG weight drops), tilam rosak, MAHAL SANGAT! |
| 18 – 21 s | TAPI... → COWAY! (record scratch, riser, beat drop) |
| 21 – 29 s | Product parade 01–08, each product slams in on its word |
| 29 – 39 s | SEMUA DALAM 1 JENAMA · benefits (air bersih, udara segar, massage, tidur lena) |
| 39 – 44 s | BULAN NI → **RM20 JE!** (coins + ka-ching) → YA, SEMUA! |
| 44 – 52 s | Urgency: BULAN NI SAHAJA · JANGAN TUNGGU · SLOT TERHAD |
| 52 – 60 s | CTA: DM SAYA SEKARANG · @ EPPY COWAY · RUMAH SELESA BERMULA HARI NI |

## How it is made
- `prep.py` cuts the products out (the washer-dryer photo is on black; the others are already transparent).
- `captions.json`: the voiceover transcribed with Whisper for word times, then corrected by hand.
- `render.py`: every scene is drawn with Skia; scene start times are in `SCENES`, word-synced events use
  the word times. Captions on a paper-tape strip highlight each word as it is spoken.
- `sound.py`: a ~99 BPM beat (both drops land on the beat) plus whooshes, splats, impacts, stamps,
  record scratch, risers, ka-ching, coins, clock ticks, dings — all synthesised from code (no third-party
  audio) and ducked under the voice.

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH
./build.sh
```
Preview frames: `python3 render.py --still 41.9 a.png 21.6 b.png`.

Fonts: Bangers, Anton, Poppins (SIL Open Font License) and Permanent Marker (Apache 2.0), from Google Fonts.
