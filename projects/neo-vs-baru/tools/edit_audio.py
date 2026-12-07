#!/usr/bin/env python3
"""Tighten the voiceover: shorten breath pauses and drop repeated lines.

    python3 tools/edit_audio.py
      in : assets/voiceover.mp3, work/transcript_raw.json
      out: public/voiceover_edit.wav  (then run tools/words.py for word timings)
"""
import json, os, subprocess
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 44100

# Pauses in the ORIGINAL audio (seconds): (gap_start, gap_end, seconds_of_silence_to_keep).
GAPS = [
    (1.58, 1.99, 0.14),   # lama? | Jangan
    (3.09, 3.46, 0.12),   # dulu! | Tukar
    (5.26, 5.50, 0.10),   # Coway | dan jimat
    (7.63, 8.09, 0.20),   # RM1,000! | Harga
    (19.05, 19.47, 0.14), # RM18. | Bulan kedua
    (20.96, 21.32, 0.14), # percuma! | Bulan ketiga
    (24.47, 24.91, 0.14), # sebulan. | Lepas tu
    (28.75, 29.21, 0.16), # RM69. | Jumlah
    (36.04, 36.53, 0.32), # RM4,838. | Maknanya  (beat before the payoff)
    (40.10, 40.64, 0.16), # RM958! | Siap servis
    (45.44, 45.90, 0.20), # sekarang! | Aliff
]
# Whole lines removed (original seconds): (cut_from, cut_to)
CUTS = [
    # "Kontrak 7 tahun, jumlahnya RM5,796." -> said again at "Jumlah bayaran turun dari RM5,796"
    (10.45 + 0.10, 15.67 - 0.10),
    # "Nak tukar penapis air lama?" -> repeats the opening hook question
    (42.44 + 0.08, 44.53 - 0.08),
]
END = 47.30


def load():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(ROOT, "assets/voiceover.mp3"),
                          "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def removals():
    rem = [(a + k / 2, b - k / 2) for a, b, k in GAPS] + list(CUTS)
    return sorted(rem)


def keep_segments(total):
    segs, t = [], 0.0
    for a, b in removals():
        segs.append((t, a)); t = b
    segs.append((t, min(END, total)))
    return segs


def mapper(segs):
    def f(t):
        out = 0.0
        for a, b in segs:
            if t <= a: return out
            if t < b: return out + (t - a)
            out += b - a
        return out
    return f


def main():
    a = load()
    segs = keep_segments(len(a) / SR)
    fade = int(0.012 * SR)
    pieces = []
    for s, e in segs:
        p = a[int(s * SR):int(e * SR)].copy()
        p[:fade] *= np.linspace(0, 1, fade); p[-fade:] *= np.linspace(1, 0, fade)
        pieces.append(p)
    out = np.concatenate(pieces)
    os.makedirs(os.path.join(ROOT, "public"), exist_ok=True)
    dst = os.path.join(ROOT, "public/voiceover_edit.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1",
                    "-i", "-", "-c:a", "pcm_s16le", dst], input=out.tobytes(), check=True)

    print(f"edited: {len(a)/SR:.2f}s -> {len(out)/SR:.2f}s")


if __name__ == "__main__":
    main()
