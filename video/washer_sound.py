#!/usr/bin/env python3
"""Sound for the washer dryer video: synthesised SFX + an upbeat music bed, ducked under the voice.
Reuses the generators in sound.py, so everything is made from code (no third-party audio).

    python3 video/washer_sound.py   -> output/_wd_mix.wav, output/_wd_voice.wav
"""
import os
import subprocess

import numpy as np

import sound as S
from sound import (SR, clink, impact, nfreq, pad_note, place, pluck, riser, shimmer, thump, tick, whoosh)

REPO = S.REPO
VOICE = os.path.join(REPO, "assets", "washer-dryer-voiceover.mp3")
DUR = 37.5
N = int(SR * DUR)
BAR = 2.18  # 110 bpm, 4/4

BRIGHT = [[48, 52, 55], [55, 59, 62], [57, 60, 64], [53, 57, 60]]   # C G Am F
TENSE = [[57, 60, 64], [53, 57, 60]]                                 # Am F


def music():
    out = np.zeros(N)
    beat = BAR / 4
    # 0 - 13.2: light, curious plucks; kick enters at 4.0
    k = 0
    while k * BAR < 13.2:
        st = k * BAR
        ch = BRIGHT[k % 4]
        place(out, pluck(nfreq(ch[0] - 12), 1.8), st, 0.22)
        for b in range(4):
            if st + b * beat >= 13.2:
                break
            if st >= 4.0:
                place(out, thump(0.25, 58), st + b * beat, 0.4)
            for s in (0, 2):
                m = ch[(b + s) % 3] + 24
                place(out, pluck(nfreq(m), 0.5), st + b * beat + s * beat / 4, 0.06)
        k += 1
    # 13.2 - 20.84: hit on RM144, then a tense minor pad under the hidden costs
    for m in (45, 52, 57, 60):
        place(out, pad_note(nfreq(m), 2.2), 13.2, 0.12)
    k = 0
    while 15.1 + k * BAR < 20.84:
        st = 15.1 + k * BAR
        for m in TENSE[k % 2]:
            place(out, pad_note(nfreq(m - 12), BAR + 0.5), st, 0.10)
        for b in range(4):
            place(out, pluck(nfreq(TENSE[k % 2][0]), 0.4), st + b * beat, 0.08)
        k += 1
    # 20.84 - end: the reveal, full bright groove
    st0 = 20.84
    k = 0
    while st0 + k * BAR < 35.6:
        st = st0 + k * BAR
        ch = BRIGHT[k % 4]
        for m in ch:
            place(out, pad_note(nfreq(m), BAR + 0.5), st, 0.08)
        place(out, pluck(nfreq(ch[0] - 12), 2.0), st, 0.25)
        for b in range(4):
            place(out, thump(0.3, 55), st + b * beat, 0.5)
            for s in range(4):
                m = ch[(b + s) % 3] + 24
                place(out, pluck(nfreq(m), 0.5), st + b * beat + s * beat / 4, 0.065)
        k += 1
    for m in (48, 55, 60, 64, 67):
        place(out, pad_note(nfreq(m), 2.2), 35.6, 0.1)
        place(out, pluck(nfreq(m + 12), 2.0), 35.6, 0.12)
    return S.lowpass(out, 6500)


# ------------------------------------------------------------------ events (match washer.py timings)
WHOOSH = [3.95, 7.8, 10.95, 15.05, 15.6, 19.95, 25.7, 29.8, 32.05]
IMPACT = [(0.0, 0.5), (6.6, 0.6), (13.2, 1.0), (20.84, 1.0), (23.2, 0.8)]
POPS = [0.0, 1.16, 1.7, 2.46, 4.08, 4.42, 5.2, 7.92, 8.08, 8.2, 8.32, 8.44, 8.56, 8.88, 9.78, 9.9, 10.02,
        11.04, 11.72, 15.18, 15.76, 17.04, 18.16, 18.86, 20.2, 21.6, 24.94, 25.74, 26.98, 28.3, 28.64, 29.96,
        30.82, 32.14, 33.22, 34.08]
KEYS = [2.6, 3.06, 3.3, 11.1, 11.3, 11.72, 11.95, 12.9]
CLINK = [6.62, 6.7, 6.8] + [13.2 + i * 0.07 for i in range(10)]
TICKS = [17.04 + i * 0.13 for i in range(16)] + [13.2 + i * 0.05 for i in range(11)]
SHIMMER = [(20.84, 84), (23.2, 91), (24.94, 84), (35.6, 79)]
TAPS = [33.6, 34.56]


def sfx():
    out = np.zeros(N)
    w = whoosh()
    for t in WHOOSH:
        place(out, w, t, 0.32)
    im = impact()
    for t, g in IMPACT:
        place(out, im, t, 0.55 * g)
    for i, t in enumerate(POPS):
        place(out, S.pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), t, 0.22)
    for t in KEYS:
        place(out, tick(), t, 0.35)
        place(out, S.pop(0.05, 1400, 1100), t, 0.15)
    for t in CLINK:
        place(out, clink(), t, 0.4)
    for t in TICKS:
        place(out, tick(), t, 0.16)
    for t, r in SHIMMER:
        place(out, shimmer(r), t, 0.35)
    for t in TAPS:
        place(out, tick(), t, 0.3)
        place(out, S.pop(0.07, 900, 600), t + 0.01, 0.25)
    place(out, riser(1.45), 11.75, 0.3)
    place(out, riser(0.9), 19.94, 0.25)
    return out


def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", VOICE, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[: min(N, len(v))] = v[:N]
    return out


def main():
    voice = load_voice()
    voice *= 0.5 / (np.percentile(np.abs(voice), 99.9) + 1e-9)
    a = np.abs(voice)
    hop = 441
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb = np.zeros_like(blocks)
    v = 0.0
    for i, b in enumerate(blocks):
        v = b if b > v else v * 0.93
        envb[i] = v
    env = np.pad(np.repeat(envb, hop), (0, 0))
    env = np.pad(env, (0, N - len(env)), constant_values=0)[:N]
    duck = 1 - 0.55 * np.clip(env / 0.25, 0, 1)
    m = music()
    m *= 0.16 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = sfx()
    s *= 0.32 / (np.percentile(np.abs(s), 99.9) + 1e-9)
    mixd = voice + m * duck + s * (1 - 0.3 * np.clip(env / 0.25, 0, 1))
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd *= fade
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(REPO, "output")
    os.makedirs(out, exist_ok=True)
    S.write_wav(os.path.join(out, "_wd_mix.wav"), mixd)
    S.write_wav(os.path.join(out, "_wd_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_wd_mix.wav, output/_wd_voice.wav")


if __name__ == "__main__":
    main()
