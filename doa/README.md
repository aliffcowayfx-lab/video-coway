# Video Doa — "Dua Malam Istimewa" (Malam Jumaat & 1 Rejab)

A 31-second vertical (9:16, 1080×1920, 30 fps) Islamic motion-graphics video for TikTok, Reels and Shorts,
built from `assets/voiceover.mp3` (from the Google Drive folder "Doa").

## Output
| File | What it is |
|---|---|
| `output/doa-malam-jumaat-1-rejab.mp4` | Final video: voice + soft ambient pad + effects |
| `output/doa-malam-jumaat-1-rejab_suara-sahaja.mp4` | Same video, voice only (no ambience) |
| `output/cover.jpg` | Cover frame ("Bertemu malam ini") |

## Scenes
1. **Dua malam istimewa bertemu**: crescent moon, a mandala drawing itself, two lights meet at the moon.
2. **Malam Jumaat & malam 1 Rejab**: two octagram medallions with الجُمُعَة and رَجَب, "Bertemu malam ini".
3. **Imam asy-Syafi'i, Kitab Al-Umm**: the five nights in which doa is hoped to be answered
   (malam Jumaat, Aidiladha, Aidilfitri, malam pertama Rejab, Nisfu Syaaban); tonight's two light up.
4. **Ambil peluang berdoa**: raised hands, then a ring of seven wishes, each popping in on its word:
   rezeki, hutang, kesihatan, jodoh, zuriat, keluarga, dosa diampunkan.
5. **Amin Ya Rabbal 'Alamin**: آمِين يَا رَبَّ الْعَالَمِين written in right-to-left with the voice.

## Sound
The original voiceover was quiet (-22 LUFS). It is now high-passed, given a little presence,
compressed and normalised in two passes to **-14 LUFS / -1 dBTP** (the TikTok/Reels/YouTube level).
The background is a sustained ambient pad only (no melody, no beat), plus synthesised chimes,
booms and whooshes. Everything is generated from code (no copyrighted audio).

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # Pillow needs libraqm for the Arabic; plus ffmpeg on PATH
./doa/build.sh
```
Captions are in `captions.json` (Whisper word timings, corrected by hand). Scene timings are in
`SCENES` and `DOA` in `render.py`. Preview one frame: `python3 doa/render.py --still 11.4 frame.png`.

Fonts (SIL Open Font License): Cinzel, Amiri, Aref Ruqaa (from Fontsource) and Poppins.
