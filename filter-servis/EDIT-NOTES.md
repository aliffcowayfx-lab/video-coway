# Edit: Servis filter purifier (TikTok/Reels 9:16)

Source: `20261023_212954_017.mp4` (Google Drive), 22.8 s, 1080×1440, 29.97 fps.
Footage is not in git (too big): download it and save as `assets/footage/servis-filter.mp4`
(re-encoded to 30 fps CFR: `ffmpeg -i <raw> -vf fps=30 -c:v libx264 -crf 17 -g 15 -c:a aac assets/footage/servis-filter.mp4`).

## Transcript (Whisper large-v3, Malay)
No voiceover. The only speech is a short, unclear murmur around **5.8–6.9 s** ("Wah…",
low confidence). Everything else is wind, traffic and handling noise.
→ The edit is driven by the visuals, with text on screen + SFX.

## What's in the source
| Source | Content | Decision |
|---|---|---|
| 0.0–1.6 | Clean pre-filter (washed) on the grass | **Kept** as the "LEPAS CUCI" still (before/after) |
| 1.6–4.6 | Pan: cigarette butts on the ground | Kept, **1.5×** |
| 4.6–4.95 | Cut / jump | Removed |
| 4.95–5.65 | The purifier unit | Kept |
| 5.65–7.1 | Feet, shaky camera, "Wah" murmur | **Removed** (awkward pause) |
| 7.1–11.3 | Open cover, pull out pre-filter (black) | Kept, **1.3×** |
| 11.3–12.4 | Putting the filter down | Removed (replaced by a freeze frame) |
| 12.4–14.5 | Lift frame, felt layer underneath | Kept, **1.4×** |
| 14.5–16.9 | Grab + flip the felt filter (black side) | Kept (1.6× then real speed for the flip) |
| 16.9–18.2 | Felt filter dark side, put down | Moved to the **front as the hook** |
| 18.2–22.8 | Static shot, filter on the floor | **Removed** (repeated/dead); one frame used as the end card |

## Timeline (17.9 s)
| Time | Visual | Text | SFX |
|---|---|---|---|
| 0.00 | HOOK: felt filter already black, punch-in | SERVIS PURIFIER / FILTER DAH **JADI HITAM 😳** | impact |
| 1.30 | Cigarette butts | "Purifier ni duduk kawasan macam ni…" + chip ⚠️ PUNTUNG ROKOK | whoosh, pop |
| 3.30 | The unit → open cover | JOM BUKA 🔧 | whoosh, pop |
| 5.77 | Pre-filter pulled out | LAPISAN 1 · PRE-FILTER | pop, thud |
| 7.23 | FREEZE + white flash + zoom, yellow circle | HABUK + **ASAP** | shutter, pop |
| 8.53 | Second layer revealed | "Bawah dia ada lagi… 👀" | whoosh |
| 10.03 | Grab + flip, shake at 11.27 | **HITAM LEGAM** (slam) | riser → impact |
| 12.02 | Split before/after, yellow line, wipe | SEBELUM / LEPAS CUCI ✨ | whoosh, sparkle |
| 15.02 | End card | "Bila last servis purifier korang? 🤔" + Komen "SERVIS" 👇 + @aliffcowayfx | whoosh, pop |

The original footage audio is kept at 40% (ambience); room tone under the stills.
SFX are synthesised in `tools/make_sfx.py` (no copyrighted audio). No music: add a trending sound in the app.

## Edit text
The hook, context, CTA and handle are variables in `index.html` (`data-composition-variables`).
Other text: edit it straight in `index.html`.

## Commands
```bash
npx hyperframes check                       # lint + layout
npx hyperframes snapshot --at 0,7.6,11.4    # frames
npx hyperframes render -q draft -o draft.mp4   # quick preview
# FINAL (only once approved):
npx hyperframes render -q delivery -o servis-filter-final.mp4
```

## Final
`renders/servis-filter-final.mp4`: 1080×1920, 30 fps, H.264 + AAC 192k, 17.9 s.
Rendered with `-q delivery`, then audio raised +6 dB with a limiter (no video re-encode):
measured −15.1 LUFS integrated, true peak −1.4 dBTP.
