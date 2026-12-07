# Coway Trade-in — Jimat RM958 (HyperFrames)

39-second vertical video built with [HyperFrames](https://hyperframes.heygen.com): `index.html` is the
whole film (HTML + GSAP), rendered to MP4 by the `hyperframes` CLI. See `EDIT-NOTES.md` for the
transcript, what was cut and the scene / SFX map.

## Pipeline
```bash
pip install faster-whisper numpy pillow            # ffmpeg on PATH, Node >= 22
python3 tools/edit_audio.py                        # tighten pauses, drop repeated lines -> public/voiceover_edit.wav
HF_HUB_DISABLE_XET=1 python3 tools/align_chunks.py # Whisper phrase by phrase (reference for the timings)
python3 tools/words.py                             # hand-checked word timings -> transcript.json
python3 tools/cutout.py                            # product photos off black -> public/*.png
python3 tools/sfx.py                               # synthesised SFX + music bed -> public/sfx, public/music.wav
npx hyperframes check                              # lint + layout + safe zones
npx hyperframes snapshot --at 1,6,14,31            # look at frames
npx hyperframes render -q draft -o preview.mp4     # quick preview
npx hyperframes render -q delivery -o work/final_raw.mp4   # final -> output/ after loudnorm -14 LUFS
```
Caption word times also live in the `WORDS` array at the top of the script in `index.html`.
