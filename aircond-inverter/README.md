# Video "Aircond Inverter vs Non-Inverter"

A 48-second vertical (1080×1920, 30 fps) animated explainer for TikTok, Reels and Shorts, built with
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
| `../output/aircond-inverter_draf.mp4` | Draft render (music + sound effects, no voice yet) |

Sound effects come from the HyperFrames bundle (Pixabay Content License, see `assets/sfx/CREDITS.md`).
Fonts: Anton and Poppins (SIL Open Font License).

## Rebuild
```bash
npm i -g hyperframes@0.10.46          # needs Node >= 22 and ffmpeg
python3 tools/gen_bilik.py && python3 tools/gen_captions.py
hyperframes check                      # lint, layout, motion, audio
hyperframes render -o ../output/aircond-inverter_draf.mp4 --quality delivery
```
Scene start times are the `data-start` values in `index.html`; beat times inside a scene are the
`B`/`BEATS` objects at the top of each scene's script.

## Adding the recorded voice
1. Put the recording in `assets/voice/` and add `<audio id="voice" ...>` to `index.html`
   (music `data-volume` down to about 0.15).
2. Get word times (e.g. `hyperframes transcribe` or by hand) into `captions.json` as `{"words": [...]}`,
   then run `tools/gen_captions.py`.
3. Move scene starts and beats to the words they belong to, then check and render.
