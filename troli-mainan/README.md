# Video Promo Troli Shopping Mainan

18-second vertical (1080×1920, 30 fps) promo for TikTok / Reels / Shorts, edited from
`assets/klip-asal.mp4` (toy fruit & vegetables poured from a basket) and the two product
photos `assets/troli-merah.jpg`, `assets/troli-hijau.jpg`.

| File | What it is |
|---|---|
| `output/troli-mainan-promo.mp4` | Final video (music + SFX + the clip's own sound) |
| `output/cover.jpg` | Cover frame (product card with "Tempah Sekarang") |

## Edit
| Time | Scene |
|---|---|
| 0.0–2.5 s | Clip, normal speed — hook "Anak suka main MASAK-MASAK?" |
| 2.5–8.0 s | The pour in smooth slow motion (motion-interpolated) — "BANYAK GILA!" |
| 8.0–11.0 s | White flash, punch-in on the pile — "Warna-warni & COMEL!" |
| 11.0–15.0 s | Panel wipes up; red and green carts slide in — "Lengkap dengan TROLI SHOPPING" |
| 15.0–18.0 s | "Hadiah terbaik untuk si kecil" + pulsing "TEMPAH SEKARANG!" button |

Colour grade: more contrast and saturation, slight sharpening (the clip is 624 px wide), soft vignette.
Music, pops, whooshes and the ding are synthesised in `sound.py` (no copyrighted audio).
Loudness normalised to −14 LUFS.

## Change text / rebuild
All on-screen words are in `TEXT` at the top of `render.py`. Then:
```bash
pip install numpy pillow   # plus ffmpeg on PATH
./build.sh
```
