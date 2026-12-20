# Video Promo Kaaf (Ahmed Al Maghribi) — Shopee Video

Video animasi menegak 20 saat (9:16, 1080×1920, 30 fps) bertema **"baru lepas mandi"**.

## Output
| Fail | Apa |
|---|---|
| `output/kaaf-shopee-video.mp4` | Video siap: muzik + bunyi air/buih |
| `output/kaaf-shopee-video_tanpa-audio.mp4` | Video tanpa audio (letak lagu trending dalam app) |
| `output/cover.jpg` | Gambar cover (frame babak CTA) |

## Babak
| Masa | Babak |
|---|---|
| 0–3.2 s | Pancuran air + "Nak bau macam BARU LEPAS MANDI sepanjang hari?" |
| 3.2–6.5 s | Botol naik dengan percikan air, titisan air pada botol, tajuk KAAF emas |
| 6.5–12.5 s | "Bau dia macam mana?" — 3 kad nota (permulaan, tengah, akhir) |
| 12.5–16 s | "Vibe dia? BARU LEPAS MANDI" — kotak + botol, buih, 4 ciri |
| 16–20 s | CTA: "TEKAN PRODUK DI BAWAH" + anak panah |

Teks penting diletak dalam kawasan selamat (y ≈ 180–1560), di luar butang kanan dan kapsyen bawah app.
Peralihan antara babak menggunakan wap putih. Semua bunyi dijana dari kod (tiada audio berhak cipta).

## Bina semula
```bash
pip install skia-python numpy pillow scipy   # + ffmpeg (skia perlukan libegl1)
./kaaf/build.sh
```
Masa babak ada di atas `video/render.py` (dan sama dalam `video/sound.py`).
Pratonton satu frame: `python3 kaaf/video/render.py --still 5.0 frame.png`.
