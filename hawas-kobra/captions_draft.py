#!/usr/bin/env python3
"""Estimated word timings for the script, used until the real ElevenLabs voiceover exists.

    python3 hawas-kobra/captions_draft.py   -> hawas-kobra/captions.json

Each line gets a time span (roughly how long a natural read takes); its words share the span
by length, with a little extra room after commas and full stops. Once the voiceover is in
assets/hawas-kobra-voice.mp3, run align.py instead: it writes real timings to the same file.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

LINES = [  # (start, end, text) in seconds
    (0.15, 3.55, "Nak bau wangi macam minyak wangi mahal… tapi harga mampu milik?"),
    (4.00, 6.35, "Kenalkan, Hawas Kobra, dari Rasasi."),
    (6.80, 10.30, "Bukaan dia segar. Halia, bergamot, dan tangerine."),
    (10.80, 14.30, "Lepas tu, teh hijau, neroli, dan sikit kayu manis."),
    (14.80, 19.00, "Dasarnya musk, kayu, dan amber. Bersih, kemas, tak pening."),
    (19.45, 23.40, "Sesuai untuk cuaca panas. Ke pejabat, ke kelas, atau dating."),
    (23.90, 26.40, "Ramai kata, tahan sampai sepuluh jam!"),
    (27.00, 29.00, "Nak cuba? DM saya sekarang."),
]


def main():
    words = []
    for s, e, line in LINES:
        toks = line.replace("…", ",").split()
        weights = [len(w.strip(",.?!")) + 2.5 for w in toks]
        pauses = [2.5 if w[-1] in ",.?!" else 0.0 for w in toks]
        total = sum(weights) + sum(pauses[:-1])
        t = s
        for i, (w, wt) in enumerate(zip(toks, weights)):
            d = (e - s) * wt / total
            words.append({"w": w, "s": round(t, 3), "e": round(t + d * 0.92, 3)})
            t += d + (e - s) * (pauses[i] / total if i < len(toks) - 1 else 0)
        words[-1]["br"] = True
    with open(os.path.join(HERE, "captions.json"), "w") as fh:
        json.dump(words, fh, ensure_ascii=False, indent=1)
    print(len(words), "words ->", os.path.join(HERE, "captions.json"))


if __name__ == "__main__":
    main()
