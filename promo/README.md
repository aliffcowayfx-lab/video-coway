# Video Promo Coway — "Jom Trade-In" (RM18 sebulan)

Video animasi menegak (9:16, 1080×1920, 30 fps, 84 saat) untuk TikTok, Reels dan Shorts,
gaya pop-art komik seperti `assets/inspirasi.jpg`. Setiap gambar produk muncul tepat pada
perkataan dalam suara latar (`assets/voiceover.mp3`).

## Hasil
| Fail | Apa |
|---|---|
| `output/coway-jom-trade-in.mp4` | Video penuh: suara + muzik + kesan bunyi |
| `output/coway-jom-trade-in_suara-sahaja.mp4` | Video sama, suara sahaja (boleh letak lagu trending sendiri dalam app) |
| `output/cover.jpg` | Gambar kulit (bingkai "SEMUA PRODUK RM18") |

## Babak (ikut suara)
| Masa | Suara | Gambar |
|---|---|---|
| 0:00 | Penapis air tersumbat… | Penapis air (kelabu) + "TERSUMBAT!" + titisan perlahan |
| 0:03 | Peti ais berkarat, bising tengah malam | Peti ais berkarat, bergegar, "BZZZT!", bulan |
| 0:07 | Aircon bocor, panas macam oven | Aircond menitis, latar jadi merah panas, termometer |
| 0:10 | Nak beli baru tapi mahal… | Tanda harga naik, "MAHAL!!", muka sedih |
| 0:14 | Eh, tunggu dulu! Ada satu peluang | "EH!?", tiket emas, produk bertukar warna |
| 0:18 | Coway, Jom Trade-In! | Tajuk besar; penapis udara LAMA → BARU |
| 0:24 | Semua produk RM18 sebulan, 7 bulan | Letupan "RM18", hujan duit syiling, kalendar 7 bulan |
| 0:27 | Senarai 8 produk RM18 | Setiap produk masuk dengan cop "RM18" tepat pada sebutan |
| 0:43 | Semua RM18! | Grid komik 8 produk |
| 0:46 | Bayangkan… | Air bersih, udara segar, tidur lena, bangun segar, sejuk & tenang |
| 0:56 | Penat kerja? Massage chair, spa | Bateri kosong → penuh, kerusi urut, "SPA" |
| 1:04 | Pemasangan/servis/waranti percuma | Tiga kad "PERCUMA!" + "Tak ada kos tersembunyi" |
| 1:10 | Stok terhad, siapa cepat dia dapat | Pita amaran, siren, bar stok berkurang |
| 1:13 | Jangan tunggu lagi, Jom Coway | "JOM TRADE-IN!", "JOM COWAY!" |
| 1:16 | DM saya 011-5110 9343, Eppy Coway | Kad akhir: produk, nombor telefon, nama |

## Bina semula
```bash
pip install skia-python numpy pillow scipy   # dan ffmpeg
./promo/build.sh
```
- Kapsyen: `src/captions.json` (masa setiap perkataan, dari Whisper, dibetulkan tangan).
- Masa babak & kesan bunyi: `src/events.py`. Animasi: `src/render.py`. Bunyi: `src/sound.py`.
- Lihat satu bingkai: `python3 promo/src/render.py --still 24.9 frame.png`.

Muzik dan kesan bunyi dijana sepenuhnya oleh kod (tiada audio berhak cipta).
Fon: Anton dan Poppins (SIL Open Font License).
