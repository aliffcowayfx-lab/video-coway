#!/usr/bin/env python3
"""Caption word timings on the EDITED voiceover -> transcript.json

Taken from tools/align_chunks.py (Whisper run phrase by phrase on public/voiceover_edit.wav)
and checked by hand against work/waveform_edit.png. Whisper misheard the long spoken numbers
and the brand name, so the text here is the corrected script.
"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
END = 37.30
W = [  # (word, start)
    ("Penapis", 0.02), ("air", 0.40), ("kat", 0.52), ("rumah", 0.70), ("dah", 0.92), ("lama?", 1.12),
    ("Jangan", 1.68), ("buang", 1.95), ("dulu!", 2.25),
    ("Tukar", 2.90), ("dengan", 3.22), ("promo", 3.32), ("trade-in", 3.66), ("Coway", 4.18),
    ("dan", 4.79), ("jimat", 4.87), ("hampir", 5.35), ("RM1,000!", 5.75),
    ("Harga", 7.07), ("biasa", 7.42), ("RM69", 7.96), ("sebulan.", 8.88),
    ("Tapi", 9.63), ("dengan", 9.95), ("trade-in,", 10.25),
    ("bulan", 11.01), ("pertama", 11.37), ("cuma", 11.61), ("RM18.", 11.99),
    ("Bulan", 13.18), ("kedua,", 13.44), ("percuma!", 13.96),
    ("Bulan", 14.81), ("ketiga", 15.05), ("hingga", 15.43), ("ke-8,", 15.73),
    ("RM18", 16.37), ("je", 17.29), ("sebulan.", 17.47),
    ("Lepas", 18.10), ("tu,", 18.42),
    ("bayar", 18.82), ("RM62", 19.22), ("je,", 20.08), ("bukan", 20.48), ("RM69.", 20.88),
    ("Jumlah", 22.09), ("bayaran", 22.41), ("turun", 22.77),
    ("dari", 23.42), ("RM5,796", 23.74), ("kepada", 26.01), ("RM4,838.", 26.33),
    ("Maknanya,", 29.16), ("anda", 29.94), ("jimat", 30.22), ("RM958!", 30.76),
    ("Siap", 32.97), ("servis", 33.30), ("setiap", 33.73), ("2", 34.11), ("bulan.", 34.27),
    ("Hubungi", 34.93), ("saya", 35.29), ("sekarang!", 35.41),
    ("Aliff", 36.02), ("Coway", 36.50), ("FX", 36.80),
]
words = [{"text": t, "start": s, "end": (W[i + 1][1] if i + 1 < len(W) else END)} for i, (t, s) in enumerate(W)]
json.dump(words, open(os.path.join(ROOT, "transcript.json"), "w"), ensure_ascii=False, indent=1)
print(len(words), "words ->", "transcript.json")
