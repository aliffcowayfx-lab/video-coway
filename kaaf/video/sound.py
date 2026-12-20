#!/usr/bin/env python3
"""Soundtrack for the Kaaf promo: shower noise, bubble pops, water drops, whooshes, shimmer and a
light, airy music bed. Everything is synthesised here (no third-party audio), so it is safe to post.

    python3 kaaf/video/sound.py   -> kaaf/output/_mix.wav
"""
import os
import wave

import numpy as np
from scipy.signal import butter, sosfilt

HERE = os.path.dirname(os.path.abspath(__file__))
KAAF = os.path.dirname(HERE)
SR = 44100
DUR = 20.0
N = int(SR * DUR)
rng = np.random.default_rng(3)

# scene times, same as render.py
T_REVEAL, T_NOTES, T_VIBE, T_CTA = 3.2, 6.5, 12.5, 16.0
CARD_T = (7.0, 8.7, 10.4)
CHIP_T = (13.9, 14.2, 14.5, 14.8)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += sig[: j - i] * gain


def bp(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)


def lp(x, f):
    return sosfilt(butter(2, f, "low", fs=SR, output="sos"), x)


def hp(x, f):
    return sosfilt(butter(2, f, "high", fs=SR, output="sos"), x)


def nf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ------------------------------------------------------------------ SFX
def whoosh(d=0.9):
    t = tt(d)
    env = np.sin(np.pi * t / d) ** 2
    x = bp(rng.standard_normal(len(t)), 400, 5000)
    return x * env / (np.abs(x).max() + 1e-9)


def bubble_pop(f0=500, f1=1400, d=0.07):
    t = tt(d)
    f = f0 + (f1 - f0) * (t / d) ** 0.6
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 55)


def drop(f0=1400, d=0.25):
    """Water 'bloop': fast upward sine glide."""
    t = tt(d)
    f = f0 * (1 + 1.6 * (1 - np.exp(-t * 30)))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22) * (1 - np.exp(-t * 900))


def shimmer(d=1.8):
    t = tt(d)
    out = np.zeros(len(t))
    for i, m in enumerate([88, 91, 95, 98, 100, 103]):
        st = int(i * 0.07 * SR)
        tt_ = t[: len(t) - st]
        out[st:] += np.sin(2 * np.pi * nf(m) * tt_) * np.exp(-tt_ * 3.5) / (1 + i * 0.3)
    return out * 0.4


def splash(d=1.0):
    t = tt(d)
    x = hp(rng.standard_normal(len(t)), 1200) * np.exp(-t * 7)
    y = x * 0.6
    for k in range(6):
        place(y, drop(rng.uniform(1000, 2400), 0.2), rng.uniform(0.02, 0.35), 0.35)
    return y / (np.abs(y).max() + 1e-9)


# ------------------------------------------------------------------ music bed
def music():
    bpm = 100
    beat = 60 / bpm
    out = np.zeros(N)
    # chords: Fmaj7, Am7, Dm9, Cmaj7 (bright, airy); two bars each
    prog_ = [[53, 57, 60, 64], [57, 60, 64, 67], [50, 57, 60, 64], [48, 55, 59, 64]]
    bar = 4 * beat
    t_all = np.arange(N) / SR
    pad = np.zeros(N)
    for k in range(int(DUR / (2 * bar)) + 1):
        ch = prog_[k % 4]
        t0 = k * 2 * bar
        d = 2 * bar + 0.6
        t = tt(d)
        env = np.minimum(1, t / 0.6) * np.minimum(1, (d - t) / 0.6)
        sig = sum(np.sin(2 * np.pi * nf(m) * t + 0.3 * np.sin(2 * np.pi * 0.25 * t)) +
                  0.4 * np.sin(2 * np.pi * nf(m) * 1.003 * t) for m in ch)
        place(pad, sig * env, t0, 0.05)
        # soft bass
        place(out, np.sin(2 * np.pi * nf(ch[0] - 12) * t) * env, t0, 0.10)
        # pluck arpeggio, 8th notes
        for s in range(16):
            m = ch[[0, 1, 2, 3, 2, 1, 3, 2][s % 8]] + 12
            tp = tt(0.5)
            pl = (np.sin(2 * np.pi * nf(m) * tp) + 0.3 * np.sin(4 * np.pi * nf(m) * tp)) * np.exp(-tp * 9)
            place(out, pl, t0 + s * beat / 2, 0.06 if s % 2 == 0 else 0.04)
    out += lp(pad, 3000)
    # light shaker on off-beats + soft kick from the reveal on
    for b in range(int(DUR / beat) + 1):
        tb = b * beat
        if tb >= T_REVEAL:
            k = tt(0.25)
            kick = np.sin(2 * np.pi * np.cumsum(55 + 90 * np.exp(-k * 30)) / SR) * np.exp(-k * 12)
            place(out, kick, tb, 0.22)
        sh = hp(rng.standard_normal(int(0.06 * SR)), 6000) * np.exp(-tt(0.06) * 60)
        place(out, sh, tb + beat / 2, 0.05 if tb >= T_REVEAL else 0.025)
    # fade in / out
    out *= np.minimum(1, t_all / 1.0) * np.minimum(1, (DUR - t_all) / 1.2)
    return out


def main():
    mus = music()
    sfx = np.zeros(N)
    # shower: filtered noise, full in the hook, fades into the reveal
    t = np.arange(N) / SR
    shw = bp(rng.standard_normal(N), 800, 9000) * 0.5 + bp(rng.standard_normal(N), 200, 900) * 0.3
    shw_env = np.clip(np.minimum(t / 0.3, (3.7 - t) / 0.9), 0, 1)
    shw_env += 0.25 * np.clip(np.minimum((t - T_VIBE) / 0.5, (T_CTA - t) / 0.5), 0, 1)  # faint in vibe scene
    sfx += shw * shw_env * 0.16
    # hook text pops
    for t0 in (0.25, 0.65, 0.95, 1.45):
        place(sfx, bubble_pop(rng.uniform(400, 600), rng.uniform(1200, 1700)), t0, 0.45)
    for i in range(5):
        place(sfx, drop(rng.uniform(1100, 1700)), 1.25 + i * 0.25 + 0.7, 0.18)
    # transitions (steam wipes)
    for tm in (T_REVEAL, T_VIBE, T_CTA):
        place(sfx, whoosh(1.0), tm - 0.55, 0.35)
    # reveal: splash as the bottle lands + shimmer on the title
    place(sfx, splash(), T_REVEAL + 0.75, 0.5)
    place(sfx, shimmer(), T_REVEAL + 0.9, 0.55)
    # notes: a whoosh + water drop per card
    place(sfx, whoosh(0.6), T_NOTES + 0.05, 0.2)
    for t0 in CARD_T:
        place(sfx, whoosh(0.5), t0 - 0.1, 0.18)
        place(sfx, drop(1300), t0 + 0.25, 0.4)
        place(sfx, drop(1800), t0 + 0.38, 0.22)
    # vibe: bubble burst + chip pops
    for i in range(10):
        place(sfx, bubble_pop(rng.uniform(450, 700), rng.uniform(1300, 2000)), T_VIBE + 0.6 + i * 0.06, 0.25)
    for t0 in CHIP_T:
        place(sfx, bubble_pop(520, 1500, 0.09), t0, 0.5)
    # CTA: shimmer + pops on the button
    place(sfx, shimmer(2.2), T_CTA + 0.6, 0.5)
    place(sfx, bubble_pop(400, 1100, 0.1), T_CTA + 1.0, 0.45)
    place(sfx, bubble_pop(380, 1000, 0.12), T_CTA + 1.4, 0.55)

    mix = mus * 0.9 + sfx
    # simple stereo widening: delay a little on the right
    d = int(0.012 * SR)
    left = mix
    right = np.concatenate([np.zeros(d), mix[:-d]]) * 0.95 + mix * 0.05
    st = np.stack([left, right], 1)
    st = np.tanh(st / (np.abs(st).max() + 1e-9) * 1.2) * 0.85
    out = os.path.join(KAAF, "output", "_mix.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    print("saved", out)


if __name__ == "__main__":
    main()
