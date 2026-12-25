#!/usr/bin/env python3
"""Music + SFX for the fridge animation, synthesised with sound.py -> output/_mix_peti.wav"""
import os

import numpy as np

import sound as S
from peti_sejuk import DUR, M0, ML, T_END, T_ONE

N = int(S.SR * DUR)
S.N = N
BEAT = 0.5


def music():
    out = np.zeros(N)
    kick, hat = S.thump(0.3, 55), S.tick()
    for k in range(int(DUR / (4 * BEAT))):
        st, ch = k * 4 * BEAT, S.LIFT[k % 4]
        for m in ch:
            S.place(out, S.pad_note(S.nfreq(m), 4 * BEAT + 0.5), st, 0.08)
        S.place(out, S.pluck(S.nfreq(ch[0] - 12), 1.6), st, 0.28)
        S.place(out, S.pluck(S.nfreq(ch[0] - 12), 0.8), st + 2.5 * BEAT, 0.2)
        for b in range(4):
            S.place(out, kick, st + b * BEAT, 0.6)
            S.place(out, hat, st + (b + 0.5) * BEAT, 0.05)
        for i, n in enumerate((0, 1, 2, 1, 0, 2, 1, 2)):
            S.place(out, S.pluck(S.nfreq(ch[n] + 24), 0.6), st + i * BEAT / 2, 0.09)
    return S.lowpass(out, 6500)


def sfx():
    out = np.zeros(N)
    w, im, tk = S.whoosh(), S.impact(), S.tick()
    modes = [M0 + i * ML for i in range(4)]
    for t in [2.65, *(m - 0.25 for m in modes), T_ONE - 0.25, T_END - 0.25]:
        S.place(out, w, t, 0.4)
    for t in (0.75, M0, modes[3] + 1.85):
        S.place(out, im, t, 0.5)
    pops = [0.75, 1.15, 3.05, 4.15, 4.7, *(3.2 + 0.17 * i for i in range(4)), T_ONE + 0.1, T_ONE + 0.45,
            T_ONE + 1.35, T_ONE + 2.35, T_END + 0.15, T_END + 0.6, T_END + 0.85, T_END + 1.1]
    for m, n in zip(modes, (3, 3, 2, 2)):
        pops += [m + 0.62 + 0.16 * k for k in range(n)]          # food lands on the shelf
        for k in range(8):                                       # temperature counting
            S.place(out, tk, m + 0.95 + 0.1 * k, 0.16)
        S.place(out, S.bell(S.nfreq(84), 1.0), m + 1.85, 0.18)
    for i, t in enumerate(pops):
        S.place(out, S.pop(f0=420 + 40 * (i % 5)), t, 0.28)
    for t in (4.3, modes[3] + 1.1, T_END + 1.1):
        S.place(out, S.shimmer(84), t, 0.3)
    for t in (T_END + 1.3, T_END + 2.1):
        S.place(out, tk, t, 0.35)
    return out


m, s = music(), sfx()
mix = 0.3 * m / np.percentile(np.abs(m), 99.5) + 0.42 * s / np.percentile(np.abs(s), 99.9)
f = int(S.SR * 1.2)
mix[-f:] *= np.linspace(1, 0, f)
S.write_wav(os.path.join(S.REPO, "output", "_mix_peti.wav"), mix * 0.95 / np.abs(mix).max())
