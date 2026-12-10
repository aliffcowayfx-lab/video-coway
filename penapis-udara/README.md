# Video Penapis Udara Coway — "Dua Cerita, Dua Ruang"

A 99-second vertical (9:16, 1080×1920, 30 fps) hand-drawn cartoon story video for TikTok, Reels and
Shorts, in the style of the sample video in Drive: simple doodle characters on a beige stage band,
wobbly "boiling" ink lines, hand-lettered text and an ornate framed text card.
Built from `assets/voiceover.mp3`, `assets/coway-studio.png` and `assets/coway-suite.png`.

## Output
| File | What it is |
|---|---|
| `output/dua-cerita-dua-ruang.mp4` | Final video: voice + music + sound effects |
| `output/dua-cerita-dua-ruang_suara-sahaja.mp4` | Same video, voice only (add your own trending sound in the app) |
| `output/cover.jpg` | Cover frame (closing card) |

## The story (scenes timed to the voiceover)
1. **Kisah 1 · Aina & Ayah**: the message, Aina, her father alone in the kampung, coughing at night,
   Aina worried in the city, she chooses **Coway Studio** (fits a small room, quiet), the phone call
   ("malam tadi ayah tidur tak terjaga"), and the framed card *"Hadiah paling mahal bukan barang. Tapi rasa tenang."*
2. **Kisah 2 · Amir & Liana**: Liana's allergy, the cat, the sneeze, Amir's dilemma, the big living room,
   **Coway Suite** pulls the dust and fur in, Liana can sit there again, Amir's secret smile.
3. **Studio & Suite**: two stories, two spaces; Hyper Vortex; from RM49 a month; DM; installation all over Malaysia.

## How it is made
- **Narration text** (`video/captions.json`): the voiceover was transcribed with Whisper for the time
  of every word, then corrected by hand. Words appear one by one as they are spoken; key words are in
  colour (teal = solution, coral = problem) with a hand-drawn underline.
- **Animation** (`video/render.py`, `video/draw.py`): every character and prop is drawn in code with Skia.
  Scene times are in `SCENES`; each `s_*` function is one scene.
- **Sound** (`video/sound.py`): soft music bed and sound effects, all synthesised (no copyrighted audio),
  ducked under the voice.

## Rebuild
```bash
pip install skia-python numpy pillow     # plus ffmpeg on PATH
./build.sh
SIGN_NAME="Nama Anda" ./build.sh         # show your name in the last line: "Saya, Nama Anda Coway."
```
Preview one frame: `python3 video/render.py --still 31.0 frame.png`.

Fonts: Chewy and Patrick Hand (SIL Open Font License, licences in `video/fonts/`).
