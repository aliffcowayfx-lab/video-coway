# Video Mesin Basuh & Pengering Coway — "Hadiah untuk Mak"

A 96-second vertical (9:16, 1080×1920, 30 fps) animated story video for TikTok, Reels and Shorts,
built entirely from `assets/voiceover.mp3` and the two product photos in `assets/`.

## Output
| File | What it is |
|---|---|
| `output/hadiah-untuk-mak.mp4` | Final video: voice + music + sound effects |
| `output/hadiah-untuk-mak_suara-sahaja.mp4` | Same video, voice only (add your own trending sound in the app) |
| `output/thumbnail-tiktok.jpg` | Designed TikTok cover (key text inside the 3:4 profile-grid crop) |
| `output/cover.jpg` | Plain frame from the video (product reveal) |

## Story (scenes follow the voiceover word by word)
1. **Hadiah untuk Mak** — gift box title
2. **Pernah tak kita terfikir… sejak kita kecil** — thought cloud, childhood memory
3. **Siapa yang paling banyak berkorban…** — a mystery silhouette, heart on "berkorban",
   laundry basket on "penat", children on "anak-anaknya" → lights up on **"Mak"**
4. **Dari kecil sampailah dewasa** — the child grows up next to Mak
5. **Basuh baju, kemas rumah, masak** — a clock that never stops, three chore cards
6. **Mak penat… tapi tetap senyum** — close-up, tired eyes turn into a smile
7. **Anak Mak terfikir… kali ini kami pula** — light bulb, hearts flip direction
8. **Kejutan! Hadiah istimewa** — gift box shakes, glows and opens
9. **Mesin basuh & pengering Coway** — product rises from the box, water spins in the drum
10. **Mak tersenyum, bukan kerana harga** — price tag crossed out
11. **Penuh kasih sayang… kini giliran anak** — heart fills, anak hugs Mak
12. **Pilihan model** — Washer 12KG · Washer + Dryer 12KG + 9KG · Washer + Dryer 10KG + 6KG
13. **Pemasangan percuma · Waranti rasmi · Servis dipercayai** — checklist
14. **Ingat…** — a balance: a mother's sacrifice vs. a small gift of comfort
15. **Lebih bersih · Lebih mudah · Lebih selesa — Kerana Mak layak untuk bahagia** + contact card: "DM saya sekarang", @epyxcoway, 011-5110 9343 (`HANDLE` / `PHONE` in `video/render.py`)

## How it is made
- **Captions** (`video/captions.json`): the voiceover was transcribed with Whisper (large-v3) for the
  time of every word, then corrected (e.g. "Kowe" → "Coway", "rasni" → "rasmi").
- **Animation** (`video/render.py`): flat characters (Mak in tudung and baju kurung, anak, child) and
  motion graphics drawn with Skia; the product photos are cut out by `video/cutout.py`.
- **Sound** (`video/sound.py`): whooshes, pops, chimes, heartbeats, bubbles and a soft piano/pad music bed,
  all synthesised from code (no copyrighted audio) and ducked under the voice.

## Rebuild
```bash
pip install skia-python numpy pillow scipy   # plus ffmpeg on PATH
./build.sh
```
To change a caption, edit `video/captions.json`. To change a scene, edit the matching `s_*` function in
`video/render.py` (scene times are in `SCENES`; graphics replace captions in the `CAPTION_OFF` windows).
Preview one frame: `python3 video/render.py --still 41.9 frame.png`.

Fonts (shared with the first video, in `../video/fonts`): Anton and Poppins (SIL Open Font License).
