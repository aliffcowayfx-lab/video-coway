# Video Penapis Air Coway — "Naik Taraf Neo" (HyperFrames)

Vertical 9:16 (1080×1920, 30 fps), ~58.7 s. Built with [HyperFrames](https://hyperframes.heygen.com)
from the Drive voiceover (Eppy, ElevenLabs) and the three product photos (Neo, Putih, Hitam).

**Status: PREVIEW only.** `preview/PREVIEW-draft.mp4` is a draft-quality render for review.
The final file has not been rendered yet.

## Edit made to the voiceover (`tools/edit_audio.py`)
| | Original | Edited |
|---|---|---|
| Hook | started on "Pernah tak telefon kita…" | opens on **"Anda antara pelanggan terpilih yang layak naik taraf."** (moved from 30.9 s) |
| Repeat | that line was also mid-video | removed from the middle: "…ulang tahun Coway ke-20, dapat teknologi terkini…" |
| Pauses | 0.33–0.55 s gaps | every gap over 0.30 s cut to 0.22 s |
| Length | 59.3 s | 57.1 s of voice |

## Timeline (scene → spoken anchor)
| Time | Scene | Motion / SFX on the word |
|---|---|---|
| 0.0 | s01 hook | "COWAY NEO?" + Neo on frame 0; stamp TERPILIH on "terpilih"; arrow NAIK TARAF |
| 3.1 | s02 telefon lama | MASIH OK, bubble NAK TUKAR?, stamp TAK ROSAK |
| 12.6 | s03 telefon baru | whip-in, ring burst on "tukar", BARU SEDAR!, LEBIH LAJU / LEBIH BEST |
| 18.5 | s04 Neo | customers → Neo rises, SETIA BERKHIDMAT, "ROSAK?" struck out |
| 25.9 | s05 keluarga | LEBIH BAIK + house + family, heart on "keluarga" |
| 29.7 | s06 20 tahun | gold ring draws, "20" slams on "ke-20", confetti, zoom-through |
| 32.6 | s07 kelebihan | Hitam unit + 4 chips on each benefit, "7" bounces |
| 38.6 | s08 jimat | counter RM0 → RM246 lands with bass hit |
| 41.9 | s09 pagi | sunrise, glass fills on "minum", AIR LEBIH BERSIH, shield KELUARGA DIJAGA |
| 48.6 | s10 pilihan | split white/black, lights PUTIH then HITAM, VS |
| 52.6 | s11 tawaran | TAWARAN TERHAD, clock + draining bar, end card EPPY COWAY |

## Rebuild
```bash
python3 tools/edit_audio.py      # voice edit -> assets/vo_edit.wav, tools/words.json
python3 tools/music_bed.py       # placeholder music bed (generated, ducked)
python3 tools/build_captions.py  # captions from words.json
npx hyperframes@0.10.15 check
npx hyperframes@0.10.15 render --quality draft -o preview/PREVIEW-draft.mp4   # preview
npx hyperframes@0.10.15 render --quality delivery -o output/final.mp4          # final (when approved)
```
SFX: bundled HyperFrames library (Pixabay licence, see `assets/sfx/CREDITS.md`).
