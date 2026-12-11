# Epy x Coway — "Last Call RM20" (HyperFrames)

A 26-second vertical promo (1080×1920, 30 fps) in which the cartoon **Epy** (`source/epy.png`) is the
spokesperson and lip-syncs to the ElevenLabs voiceover (`project/assets/voice-epy.mp3`).
Built with [HyperFrames](https://hyperframes.heygen.com) (HTML + GSAP rendered to MP4).

## Output
| File | What it is |
|---|---|
| `out/epy-coway-last-call-rm20.mp4` | Final video: voice + beat + sound effects, loudness −14 LUFS |
| `out/cover.jpg` | Cover frame (the call-to-action screen) |

## Scenes (timed to the words)
1. **LAST CALL!** on red, hazard tape, flash and camera punch
2. **SEMUA PRODUK coway HANYA RM20 /sebulan**, with a burst of coins on "RM20"
3. 8 product cards pop in, each on the word: massage chair, aircon, water filter, air purifier,
   outdoor filter, mattress set, fridge, washer dryer
4. **YA, SEMUA! RM20 JE!** The cards collapse into a gold stamp, then confetti
5. **TAPI… BULAN NI SAHAJA!** Red alarm look and a spinning stopwatch
6. CTA: chat bubble "MESEJ SAYA SEKARANG!", **@epyxcoway**, the phone number typed digit by digit,
   then **SEBELUM TERLAMBAT!**

Word-by-word captions run throughout. Epy's mouth (3 cartoon mouth shapes) follows the loudness of the
voice frame by frame, and his head bobs as he talks.

## How it is made
- `tools/cutout.py`: removes the white background from Epy
- `tools/mouths.py`: draws the open-mouth shapes that sit over his smile
- `tools/sound.py`: a 128-BPM beat, whooshes, impacts, coins, ticks and blips, all synthesised from code
  (no copyrighted audio) and ducked under the voice. Also writes `visemes.json` (lip-sync).
- `tools/timing.py`: the corrected transcript with the time of each word (from Whisper large-v3)
- `tools/template.html` + `tools/build_html.py`: produce `project/index.html` (the HyperFrames composition)

## Rebuild
```bash
npm install                       # hyperframes CLI
pip install numpy scipy pillow    # plus ffmpeg on PATH
./build.sh
```
To fix a caption or a time, edit `tools/timing.py`. To change the look, edit `tools/template.html`.
Then run `./build.sh`. Preview a frame: `cd project && npx hyperframes snapshot --at 12.5`.
