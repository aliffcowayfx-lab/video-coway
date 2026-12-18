#!/usr/bin/env python3
"""Soft, light music bed for the film (48 s, 100 BPM), synthesised so it is free to post.
    python3 tools/music.py   -> assets/music/bed.mp3"""
import os
import subprocess

import numpy as np
from scipy.signal import lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
SR, DUR = 44100, 48.0
N = int(SR * DUR)
BEAT = 0.6
BAR = 4 * BEAT
rng = np.random.default_rng(3)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, g=1.0):
    i = int(t0 * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * g


def lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    return lfilter([1 - a], [1, -a], x)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def pluck(f, d=0.9):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * t) * np.exp(-t * (3 + 2.4 * k)) / k ** 1.5 for k in range(1, 6))
    return s * np.minimum(1, t / 0.003)


def pad(f, d):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * (1 + det) * t + k) / k ** 2 for k in range(1, 5) for det in (-0.003, 0.003))
    return s * np.minimum(1, t / 0.4) * np.clip((d - t) / 0.5, 0, 1)


def kick():
    t = tt(0.32)
    f = 52 + 90 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)


def shaker():
    t = tt(0.08)
    x = rng.standard_normal(len(t))
    x = x - lp(x, 5000)
    return x * np.exp(-t * 60) * 0.5


def bass(f, d):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.minimum(1, t / 0.01) * np.exp(-t * 1.6)


CHORDS = [[53, 57, 60, 64], [55, 59, 62, 65], [52, 55, 59, 62], [57, 60, 64, 67]]  # Fmaj7 G7 Em7 Am7


def main():
    out = np.zeros(N)
    # hook: held chord + a soft rise into the rooms
    for m in (57, 60, 64):
        place(out, pad(hz(m), 3.9), 0.0, 0.09)
    t = tt(1.6)
    nz = lp(rng.standard_normal(len(t)), 3000) * (t / 1.6) ** 2
    place(out, nz, 2.0, 0.05)
    # groove from 3.6 s
    t0, k = 3.6, 0
    while t0 + k * BAR < 46.0:
        st = t0 + k * BAR
        ch = CHORDS[k % 4]
        bright = 27.4 <= st < 33.4
        for m in ch:
            place(out, pad(hz(m), BAR + 0.5), st, 0.055)
        place(out, bass(hz(ch[0] - 12), BAR), st, 0.22)
        arp = [ch[0], ch[2], ch[1], ch[3], ch[2], ch[0] + 12, ch[3], ch[1]]
        for i, m in enumerate(arp):
            place(out, pluck(hz(m + 12)), st + i * BEAT / 2, 0.12 if i % 2 == 0 else 0.08)
            if bright:
                place(out, pluck(hz(m + 24), 0.5), st + i * BEAT / 2 + BEAT / 4, 0.045)
        for b in range(4):
            if b in (0, 2) or bright:
                place(out, kick(), st + b * BEAT, 0.35)
            place(out, shaker(), st + b * BEAT + BEAT / 2, 0.18)
        k += 1
    # end chord
    for m in (53, 60, 64, 69):
        place(out, pad(hz(m), 2.6), 45.2, 0.07)
        place(out, pluck(hz(m + 12), 2.0), 45.2, 0.1)
    out = lp(out, 7000)
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    out *= fade
    out *= 0.7 / np.abs(out).max()
    x16 = (out * 32767).astype(np.int16)
    dst = os.path.join(HERE, "..", "assets", "music", "bed.mp3")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-ac", "2", "-c:a", "libmp3lame", "-b:a", "256k", dst], input=x16.tobytes(), check=True)
    print("wrote", os.path.normpath(dst))


if __name__ == "__main__":
    main()
