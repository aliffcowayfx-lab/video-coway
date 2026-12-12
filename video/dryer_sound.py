#!/usr/bin/env python3
"""Sound for the dryer-modes video: voiceover + upbeat synthesised music bed + SFX timed to
dryer_render.py. Music and SFX are generated from code (no third-party audio) and ducked under the voice.

    python3 video/dryer_sound.py   -> output/_dryer_mix.wav    (voice + music + sfx)
                                   -> output/_dryer_voice.wav  (voice only, padded)
"""
import os
import subprocess

import numpy as np

import sound as S
from sound import SR, bell, impact, lowpass, nfreq, pad_note, place, pluck, pop, riser, shimmer, thump, tick, tt, \
    whoosh, write_wav

import dryer_render as D

DUR = D.DUR
N = int(SR * DUR)
rng = np.random.default_rng(5)

CHORDS = [[48, 52, 55], [55, 59, 62], [57, 60, 64], [53, 57, 60]]  # C G Am F
BAR = 2.0  # 120 bpm


def hat():
    t = tt(0.05)
    x = rng.standard_normal(len(t))
    x -= lowpass(x, 5000)
    return x * np.exp(-t * 90)


def music():
    out = np.zeros(N)
    beat = BAR / 4
    k = 0
    while k * BAR < DUR - 0.5:
        st = k * BAR
        ch = CHORDS[k % 4]
        for m in ch:
            place(out, pad_note(nfreq(m), BAR + 0.5), st, 0.08)
        place(out, pluck(nfreq(ch[0] - 12), 1.8), st, 0.28)
        place(out, pluck(nfreq(ch[0] - 12), 0.9), st + beat * 2.5, 0.18)
        for b in range(4):
            tb = st + b * beat
            if tb >= 1.04:
                place(out, thump(0.28, 56), tb, 0.6)
                place(out, hat(), tb + beat / 2, 0.12)
            for s in range(2):
                m = ch[(b * 2 + s) % 3] + 24 + (12 if (b == 3 and s == 1) else 0)
                place(out, pluck(nfreq(m), 0.45), tb + s * beat / 2, 0.075 if tb >= 1.04 else 0.05)
        k += 1
    for m in (48, 55, 60, 64, 67):  # ending chord
        place(out, pad_note(nfreq(m), 2.6), DUR - 3.0, 0.1)
        place(out, pluck(nfreq(m + 12), 2.4), DUR - 3.0, 0.12)
    return lowpass(out, 7000)


def hiss(d):
    t = tt(d)
    x = rng.standard_normal(len(t))
    x -= lowpass(x, 2500)
    return x * np.minimum(1, t / 0.15) * np.minimum(1, (d - t) / 0.4).clip(0) * 0.5


def rumble(d):
    t = tt(d)
    x = lowpass(rng.standard_normal(len(t)), 220)
    x /= np.abs(x).max() + 1e-9
    wob = 0.6 + 0.4 * np.sin(2 * np.pi * 1.6 * t)
    clunk = np.zeros(len(t))
    for c0 in np.arange(0.2, d, 0.62):
        place(clunk, thump(0.18, 90), c0, 0.5)
    return (x * wob + clunk) * np.minimum(1, t / 0.2) * np.minimum(1, (d - t) / 0.3).clip(0)


def sfx():
    out = np.zeros(N)
    scene_starts = [D.T_OVER] + D.MODE_T + [D.T_SUM, D.T_CTA]
    for t in scene_starts:
        place(out, whoosh(), t - 0.3, 0.4)
    place(out, impact(), 1.04, 0.7)
    place(out, rumble(3.4), 0.1, 0.35)
    pops = [0.0, 2.0] + [1.45 + i * 0.12 for i in range(4)]
    pops += [D.T_OVER + x for x in (0.1, 0.74)] + [D.T_OVER + 0.3 + i * 0.2 for i in range(4)]
    for t0, k in zip(D.MODE_T, D.KK):
        pops += [t0 + k["chip"], t0 + k["sub"], t0 + k["b1"], t0 + k["b2"]]
        place(out, shimmer(84), t0 + k["title"], 0.3)
        place(out, impact(0.6), t0 + k["title"], 0.25)
    pops += [D.T_SUM + 0.05] + [D.T_SUM + 0.3 + i * 0.32 for i in range(4)] + [D.T_SUM + 1.35]
    pops += [D.T_CTA + x for x in (0.03, 0.77, 1.55, 2.83)]
    for i, t in enumerate(sorted(pops)):
        place(out, pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), t, 0.25)
    def ill(i):  # when mode i's illustration starts (its li = 0)
        return D.MODE_T[i] + D.KK[i]["ill"]

    # mode 1: folded clothes landing on the shelves
    for idx in range(9):
        place(out, thump(0.12, 140), ill(0) + 0.55 + idx * 0.13 + 0.12, 0.25)
    place(out, shimmer(88), ill(0) + 2.0, 0.22)
    # mode 2: stopwatch ticks, then a ding when the shirt is ready
    for i in range(10):
        place(out, tick(), ill(1) + 0.2 + i * 0.13, 0.18)
    place(out, bell(nfreq(88)), ill(1) + 1.0, 0.25)
    # mode 3: iron steam
    place(out, hiss(2.6), ill(2) + 0.4, 0.3)
    place(out, shimmer(86), ill(2) + 3.0, 0.2)
    # mode 4: "done" chime, then the drum turning in bursts
    place(out, bell(nfreq(84)) + bell(nfreq(91)) * 0.6, ill(3) + 0.2, 0.22)
    li0 = ill(3) + 0.4
    for n in range(5):
        place(out, rumble(0.75), li0 + n * 1.6, 0.4)
    place(out, shimmer(79), D.T_CTA + 0.2, 0.3)
    return out


def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(D.REPO, "assets", "dryer-voiceover.mp3"),
                          "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[: min(N, len(v))] = v[:N]
    return out


def main():
    voice = load_voice()
    voice *= 0.5 / (np.percentile(np.abs(voice), 99.9) + 1e-9)
    a = np.abs(voice)  # envelope for ducking: fast attack, slow release
    hop = 441
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb, v = np.zeros_like(blocks), 0.0
    for i, b in enumerate(blocks):
        v = b if b > v else v * 0.93
        envb[i] = v
    env = np.repeat(envb, hop)
    env = np.clip(np.pad(env, (0, N - len(env))) / 0.25, 0, 1)
    m = music()
    m *= 0.20 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = sfx()
    s *= 0.30 / (np.percentile(np.abs(s), 99.9) + 1e-9)
    mixd = voice + m * (1 - 0.55 * env) + s * (1 - 0.3 * env)
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd *= fade
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(D.REPO, "output")
    os.makedirs(out, exist_ok=True)
    write_wav(os.path.join(out, "_dryer_mix.wav"), mixd)
    write_wav(os.path.join(out, "_dryer_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_dryer_mix.wav, output/_dryer_voice.wav")


if __name__ == "__main__":
    main()
