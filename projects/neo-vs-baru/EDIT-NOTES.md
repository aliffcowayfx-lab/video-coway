# Coway Trade-in — Jimat RM958 · nota edit

Video 9:16 (1080×1920, 30 fps) dibina dengan **HyperFrames** (HTML + GSAP → MP4).
Bahan dari Google Drive: `ElevenLabs … Suara aku sendiri woi.mp3`, `Neo.jpeg`, `Coway baru.jpeg`.

## 1. Transcript asal (47.5 s, Whisper large-v3)

| Masa | Ayat |
|---|---|
| 0.00 | Penapis air kat rumah dah lama? |
| 1.54 | Jangan buang dulu! |
| 3.04 | Tukar dengan promo trade-in Coway dan jimat hampir RM1,000! |
| 7.64 | Harga biasa RM69 sebulan. |
| 10.44 | ~~Kontrak 7 tahun, jumlahnya RM5,796.~~ **(dibuang)** |
| 15.14 | Tapi dengan trade-in, bulan pertama cuma RM18. |
| 18.94 | Bulan kedua, percuma! |
| 20.90 | Bulan ketiga hingga ke-8, RM18 je sebulan. |
| 24.46 | Lepas tu, bayar RM62 je, bukan RM69. |
| 28.28 | Jumlah bayaran turun dari RM5,796 kepada RM4,838. |
| 36.06 | Maknanya, anda jimat RM958! |
| 39.94 | Siap servis setiap 2 bulan. |
| 42.96 | ~~Nak tukar penapis air lama?~~ **(dibuang)** |
| 44.10 | Hubungi saya sekarang! |
| 45.52 | Aliff Coway FX |

Kira-kira disemak: 69 × 84 = 5,796 · 18 + 0 + 6×18 + 76×62 = 4,838 · 5,796 − 4,838 = **958** ✔

## 2. Apa yang dipotong (47.5 s → 37.5 s)

- **Ayat berulang** — "Kontrak 7 tahun, jumlahnya RM5,796" (−5.0 s): angka RM5,796 disebut semula di
  "Jumlah bayaran turun dari RM5,796…". Maklumat "7 tahun" kekal di skrin ("Kontrak 7 tahun (84 bulan)", "BLN 9–84").
- **Ayat berulang** — "Nak tukar penapis air lama?" (−2.0 s): ulang soalan hook di awal video.
- **Jeda janggal** — 11 jeda nafas 0.25–0.55 s dipendekkan ke 0.10–0.20 s (−3.0 s).
  Satu jeda sengaja dikekalkan lebih panjang (0.32 s) sebelum "Maknanya…" sebagai *beat* sebelum payoff RM958.

Untuk pulihkan mana-mana ayat: buang baris berkaitan dalam `CUTS` di `tools/edit_audio.py`.

## 3. Hook (0–3 s)

Audio dibuka terus dengan soalan (tiada senyap di depan). Visual:
penapis lama (ton sepia + habuk) dalam jam yang berpusing laju → "DAH LAMA?" menghentak dengan gegaran →
unit mula senget masuk tong sampah → cop merah **"JANGAN BUANG!"** menghentak dan unit melantun balik.
Janji "jimat hampir RM1,000" muncul pada 4.8 s dengan kaunter + hujan syiling.

## 4. Peta babak, animasi & SFX (masa video akhir)

| Masa | Suara | Visual / motion graphics | SFX |
|---|---|---|---|
| 0.0–1.6 | Penapis air… dah lama? | Neo lama + jam berpusing, "DAH LAMA?" slam | boom, detik jam, stamp |
| 1.7–2.9 | Jangan buang dulu! | Tong sampah naik, unit senget, cop "JANGAN BUANG!" + kilat merah | whoosh, stamp kuat |
| 2.9–4.8 | Tukar… promo trade-in Coway | Neo tercampak keluar, Coway baru meluncur masuk + cahaya, pil "⇄ PROMO TRADE-IN" | swoosh ×2, sparkle |
| 4.8–7.0 | …jimat hampir RM1,000! | Kaunter RM0→RM1,000 emas, sinar berpusing, letupan syiling | riser, syiling, ka-ching |
| 7.1–9.6 | Harga biasa RM69 sebulan | Kad harga putih | whoosh, pop |
| 9.6–22.0 | Tapi dengan trade-in… bukan RM69 | Carta bar bulanan: garis RM69 · Bln 1 RM18 · Bln 2 **PERCUMA!** · Bln 3–8 RM18 · Bln 9–84 RM62 · RM69 dicoret, "−RM7/BLN" | slash, pop setiap bar, ka-ching (percuma) |
| 22.1–29.1 | Jumlah bayaran… RM4,838 | RM5,796 dicoret merah, anak panah, kaunter menurun → **RM4,838** hijau | whoosh, thud, slash, riser |
| 29.2–32.9 | Maknanya, anda jimat RM958! | Skrin malap → "ANDA JIMAT" → **RM958!** slam, sinar, syiling + konfeti, bukti 5,796 − 4,838 | muzik berhenti, riser → BOOM, hujan syiling, sparkle, muzik masuk semula |
| 33.0–34.9 | Siap servis setiap 2 bulan | Coway + ikon spanar/titisan/tick mengorbit, "SETIAP **2** BULAN" | whoosh, clink, pop |
| 34.9–39.4 | Hubungi saya sekarang! Aliff Coway FX | Ikon telefon bergetar, "SEKARANG!" berdenyut, papan nama **aliffcowayfx** berkilat + cincin denyut, nombor **014-5341758** | notifikasi, sparkle, pop, hit |

Caption: highlight perkataan demi perkataan; angka & kata kunci jadi kuning.
Semua teks berada dalam safe zone TikTok / Reels / Shorts (y 290–1245).
Bunyi & muzik disintesis dari kod (`tools/sfx.py`) — tiada audio berhakcipta.

## 5. Kad penutup

- Papan nama: **aliffcowayfx** (huruf kecil, macam handle) + **014-5341758**.
- Kad penutup dipanjangkan 1 s (video 39.4 s) supaya nombor telefon sempat dibaca.
- `Neo.jpeg` dianggap penapis **lama** (yang di-trade-in), `Coway baru.jpeg` unit **baru**.

## 6. Output

- `output/coway-trade-in-jimat-rm958.mp4` — final 1080×1920, 30 fps, audio -14 LUFS (sasaran TikTok/Reels).
- `preview/` — preview draf lama + storyboard.
