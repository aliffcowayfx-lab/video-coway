# Video "Aircond Inverter vs Non-Inverter"

A 50-second vertical (1080×1920, 30 fps) animated explainer for TikTok, Reels and Shorts, built with
[HyperFrames](https://hyperframes.heygen.com) (HTML + GSAP rendered to MP4).

Story: two identical bedrooms, one night (10 PM to 7 AM). The non-inverter room's compressor cycles
full-on and off, so the temperature zig-zags. The inverter room's compressor runs fast, then slows
down and keeps running, so the temperature holds at 24°. Then come the savings, the cost over time,
which one to pick, and the call to action.

## Files
| Path | What it is |
|---|---|
| `SKRIP.md` | Voiceover script (Malay) with recording tips |
| `index.html` | Root composition: scene slots, music and sound effects |
| `compositions/*.html` | One file per scene: `hook`, `bilik` (the two rooms), `jimat`, `kos`, `pilih`, `cta`, plus `captions` |
| `captions.json` | Caption timings (draft: from the script; later: word times from the recorded voice) |
| `tools/gen_bilik.py` | Writes `compositions/bilik.html` (both rooms share one drawing; edit here and re-run) |
| `tools/gen_captions.py` | Writes `compositions/captions.html` from `captions.json` |
| `tools/music.py` | Synthesises the music bed `assets/music/bed.mp3` (free to post) |
| `assets/voice/suara.mp3` | Voiceover (ElevenLabs), with `transcript.json` (whisper word times) |
| `tools/voice_words.py` | Turns the transcript into `captions.json`, fixing misheard words |
| `../output/aircond-inverter.mp4` | Final video: voice + music + sound effects |
| `../output/aircond-inverter_tanpa-muzik.mp4` | Same, without music (add a trending sound in the app) |
| `../output/cover-aircond.jpg` | Cover frame (the 30–50% moment) |

Sound effects come from the HyperFrames bundle (Pixabay Content License, see `assets/sfx/CREDITS.md`).
Fonts: Anton and Poppins (SIL Open Font License).

## Rebuild
```bash
npm i -g hyperframes@0.10.46          # needs Node >= 22 and ffmpeg
python3 tools/gen_bilik.py && python3 tools/gen_captions.py
hyperframes check                      # lint, layout, motion, audio
hyperframes render -o ../output/aircond-inverter.mp4 --quality delivery
```
Scene start times are the `data-start` values in `index.html`; beat times inside a scene are the
`B`/`BEATS` objects at the top of each scene's script.

## Changing the voice
1. Replace `assets/voice/suara.mp3`, then transcribe it:
   `hyperframes transcribe assets/voice/suara.mp3 --model small --language ms --engine whisper`
2. `python3 tools/voice_words.py && python3 tools/gen_captions.py`
3. Move scene starts (`index.html`) and beats (`B`/`BEATS` in each scene) to their words, then
   check, render, and normalise loudness:
   `ffmpeg -i in.mp4 -c:v copy -af "loudnorm=I=-14:TP=-2:LRA=11,alimiter=limit=0.82:level=0" -c:a aac -b:a 192k out.mp4`
