#!/usr/bin/env python3
"""Soundtrack: synthesised 125 BPM beat + SFX + the original voice from the installation clips.

    python3 src/sound.py  -> build/mix.wav        (music + sfx + clip audio)
                          -> build/nomusic.wav    (sfx + clip audio, add your own trending sound)
All music and effects are generated here from code, so there is no copyrighted audio.
"""
import os
import subprocess
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import BEAT, CLIP_T, DUR, HITS, POPS, SCENES, WHOOSHES, b  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
SR = 44100
N = int(SR * (DUR + 0.6))
rng = np.random.default_rng(3)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(round(t0 * SR))
    if i >= len(buf) or i + len(sig) <= 0:
        return
    s = sig
    if i < 0:
        s, i = sig[-i:], 0
    j = min(len(buf), i + len(s))
    buf[i:j] += s[: j - i] * gain


def lp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, "low", fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, "high", fs=SR, output="sos"), x)


def bp(x, f0, f1, order=2):
    return signal.sosfilt(signal.butter(order, [f0, f1], "band", fs=SR, output="sos"), x)


def nf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


# ------------------------------------------------------------------ drums
def kick():
    t = tt(0.42)
    f = 45 + 130 * np.exp(-t * 32)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    click = hp(rng.standard_normal(len(t)), 2000) * np.exp(-t * 250) * 0.3
    return np.tanh(2.2 * (body + click)) * 0.9


def clap():
    t = tt(0.32)
    nz = bp(rng.standard_normal(len(t)), 900, 5000)
    env = np.zeros_like(t)
    for d in (0, 0.011, 0.022):
        env += (t >= d) * np.exp(-np.clip(t - d, 0, None) * (60 if d < 0.02 else 14))
    return norm(nz * env) * 0.8


def hat(open_=False):
    t = tt(0.25 if open_ else 0.06)
    nz = hp(rng.standard_normal(len(t)), 7000)
    return norm(nz * np.exp(-t * (14 if open_ else 80))) * 0.5


def snare_roll(t0, t1, n):
    out = []
    for i in range(n):
        x = i / n
        out.append((t0 + (t1 - t0) * x, 0.25 + 0.6 * x))
    return out


# ------------------------------------------------------------------ synths
def saw(f, d):
    t = tt(d)
    ph = (f * t) % 1
    return 2 * ph - 1


def supersaw(f, d, n=5, spread=0.012):
    t = tt(d)
    out = np.zeros_like(t)
    for k in range(n):
        det = 1 + spread * (k - (n - 1) / 2) / ((n - 1) / 2)
        out += 2 * ((f * det * t + rng.uniform()) % 1) - 1
    return out / n


def stab(f_list, d=0.34):
    t = tt(d)
    x = sum(supersaw(f, d) for f in f_list) / len(f_list)
    x = lp(x, 3800)
    return x * np.exp(-t * 7) * np.minimum(1, t / 0.004)


def pad(f_list, d):
    t = tt(d)
    x = sum(supersaw(f, d, 7, 0.008) for f in f_list) / len(f_list)
    x = lp(x, 1600)
    env = np.minimum(1, t / 0.25) * np.clip((d - t) / 0.3, 0, 1)
    return x * env


def bass_note(f, d):
    t = tt(d)
    x = 0.7 * np.sin(2 * np.pi * f * t) + 0.3 * lp(saw(f, d), 600)
    return np.tanh(1.5 * x) * np.minimum(1, t / 0.005) * np.clip((d - t) / 0.02, 0, 1)


def pluck(f, d=0.3):
    t = tt(d)
    x = sum(np.sin(2 * np.pi * k * f * t) * np.exp(-t * (8 + 6 * k)) / k for k in range(1, 6))
    return x * np.minimum(1, t / 0.002)


# ------------------------------------------------------------------ SFX
def whoosh(d=0.45):
    t = tt(d)
    nz = rng.standard_normal(len(t))
    env = np.sin(np.pi * t / d) ** 2
    # sweep a band-pass upward by mixing two filtered copies
    lo, hi = bp(nz, 300, 1500), bp(nz, 1500, 8000)
    x = lo * (1 - t / d) + hi * (t / d)
    return norm(x * env)


def impact():
    t = tt(1.2)
    f = 36 + 70 * np.exp(-t * 10)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.0)
    nz = lp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 22)
    return np.tanh(1.8 * (sub + 0.7 * norm(nz))) * 0.9


def blip(f0=500, f1=1300, d=0.08):
    t = tt(d)
    f = f0 + (f1 - f0) * (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 40)


def bubble(f0):
    t = tt(0.07)
    f = f0 * (1 + 2.5 * t / 0.07)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.07) ** 2


def drip():
    t = tt(0.25)
    f = 900 + 1400 * np.exp(-t * 60)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22) * 0.8


def splash():
    t = tt(1.4)
    nz = rng.standard_normal(len(t))
    x = bp(nz, 400, 6000) * np.exp(-t * 3.5) * np.minimum(1, t / 0.01)
    out = norm(x) * 0.7
    for _ in range(30):
        place(out, bubble(rng.uniform(300, 1200)), rng.uniform(0.05, 1.1), rng.uniform(0.1, 0.35))
    return out


def riser(d):
    t = tt(d)
    nz = rng.standard_normal(len(t))
    x = lp(nz, 500) * (1 - t / d) + hp(nz, 2500) * (t / d)
    tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / d) ** 2) / SR)
    return (0.6 * norm(x) + 0.25 * tone) * (t / d) ** 2


def chime(f):
    t = tt(1.0)
    return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-t * 4)) * np.exp(-t * 4)


# ------------------------------------------------------------------ arrangement
PROG = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]   # C G Am F
ROOT_N = [36, 43, 45, 41]


def music():
    out = np.zeros(N)
    K, C, HC, HO = kick(), clap(), hat(), hat(True)
    drop_start, drop_end = b(8), b(96)
    breakdown = (b(76), b(84))
    # --- hook: dark drone + ticking hats
    t = tt(b(8) + 0.2)
    drone = (np.sin(2 * np.pi * 41.2 * t) + 0.5 * np.sin(2 * np.pi * 61.7 * t)) * np.minimum(1, t / 0.2)
    place(out, drone, 0, 0.25)
    for i in range(16):
        place(out, HC, b(i * 0.5), 0.25)
    for bt in (0, 1, 4, 5):
        place(out, K, b(bt), 0.9)
    place(out, riser(b(2.5)), b(5.5), 0.45)
    for t0, g in snare_roll(b(6), b(8), 16):
        place(out, C, t0, g * 0.5)
    # --- main groove
    nbeats = int(round((drop_end - drop_start) / BEAT))
    for i in range(nbeats):
        tb = drop_start + i * BEAT
        bar = int(i // 4)
        ch = PROG[bar % 4]
        in_break = breakdown[0] <= tb < breakdown[1]
        if not in_break:
            place(out, K, tb, 0.95)
            if i % 2 == 1:
                place(out, C, tb, 0.55)
            place(out, HO, tb + BEAT / 2, 0.22)
            place(out, HC, tb + BEAT / 4, 0.12)
            place(out, HC, tb + 3 * BEAT / 4, 0.12)
            # off-beat house bass
            place(out, bass_note(nf(ROOT_N[bar % 4]), BEAT * 0.45), tb + BEAT / 2, 0.55)
        else:  # breakdown: half-time pulse, sustained bass and claps so it stays full
            if i % 4 == 0:
                place(out, K, tb, 0.7)
                place(out, bass_note(nf(ROOT_N[bar % 4]), 4 * BEAT * 0.95), tb, 0.4)
            if i % 4 == 2:
                place(out, C, tb, 0.45)
            place(out, HC, tb + BEAT / 2, 0.15)
        # chord stab on the "and" of 2 and on 4
        if i % 4 in (1, 3):
            place(out, stab([nf(m) for m in ch]), tb + (BEAT / 2 if i % 4 == 1 else 0), 0.22)
        # sixteenth plucks
        for s in range(4):
            m = ch[(i + s) % 3] + 12 + (12 if s == 3 else 0)
            place(out, pluck(nf(m), 0.22), tb + s * BEAT / 4, 0.06 if not in_break else 0.16)
        if i % 4 == 0:
            place(out, pad([nf(m - 12) for m in ch], 4 * BEAT + 0.2), tb, 0.30 if in_break else 0.08)
    # breakdown riser + roll into CTA
    place(out, riser(breakdown[1] - breakdown[0]), breakdown[0], 0.7)
    for t0, g in snare_roll(b(82), b(84), 16):
        place(out, C, t0, g * 0.45)
    # final chord
    for m in (48, 60, 64, 67, 72):
        place(out, pad([nf(m)], 1.6), b(96) - 0.05, 0.12)
    place(out, K, b(96), 0.9)
    return out


def sfx():
    out = np.zeros(N)
    w, im = whoosh(), impact()
    for t in WHOOSHES:
        place(out, w, t - 0.1, 0.35)
    for t in HITS:
        place(out, im, t, 0.55)
    for t in POPS:
        place(out, blip(), t, 0.3)
    # drips in the hook (match the faucet animation period 0.9 s)
    for i in range(5):
        place(out, drip(), 0.25 + i * 0.9, 0.35)
    place(out, splash(), b(8), 0.55)
    for i in range(10):   # bubbles as the pump appears
        place(out, bubble(rng.uniform(500, 1400)), b(10) + i * 0.06, 0.25)
    # ka-ching on the order button
    for k, f in enumerate([1568, 2093, 2637]):
        place(out, chime(f), b(88) + 0.05 + k * 0.07, 0.22)
    # check / stop accents in the footage
    place(out, blip(700, 1600, 0.12), CLIP_T[1][0] + 1.2, 0.35)
    place(out, blip(900, 300, 0.15), CLIP_T[3][0] + 1.0, 0.35)
    return out


def clip_audio():
    """Original sound of the installation video, cut to the same clips."""
    src = os.path.join(BUILD, "_src.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", os.path.join(ROOT, "assets", "video-pemasangan.mp4"),
                    "-ac", "1", "-ar", str(SR), src], check=True)
    sr, x = wavfile.read(src)
    x = hp(x.astype(np.float64) / 32768, 110)
    out = np.zeros(N)
    fade = int(0.03 * SR)
    for st, en, s0 in CLIP_T:
        seg = x[int(s0 * SR): int((s0 + en - st) * SR)].copy()
        ramp = np.linspace(0, 1, fade)
        seg[:fade] *= ramp
        seg[-fade:] *= ramp[::-1]
        place(out, seg, st)
    os.remove(src)
    # bring the voice up to a clear level
    rms = np.sqrt(np.mean(out[out != 0] ** 2)) + 1e-9
    return out * (0.12 / rms)


def duck_env():
    """music level: low during the footage so the real sound is heard"""
    t = np.arange(N) / SR
    st = next(s for n, s, e in SCENES if n == "footage")
    en = next(e for n, s, e in SCENES if n == "footage")
    e = np.ones(N)
    e[(t >= st) & (t < en)] = 0.38
    k = int(0.08 * SR)
    return np.convolve(e, np.ones(k) / k, mode="same")


def write(path, x):
    x = x / max(1.0, np.abs(x).max() / 0.95)
    st = np.stack([x, x], axis=1)
    wavfile.write(path, SR, (st * 32767).astype(np.int16))


def main():
    os.makedirs(BUILD, exist_ok=True)
    m = music() * duck_env()
    m = np.tanh(1.2 * m) * 0.8
    s, v = sfx(), clip_audio()
    write(os.path.join(BUILD, "mix.wav"), 0.75 * m + 0.6 * s + v)
    write(os.path.join(BUILD, "nomusic.wav"), 0.6 * s + v)
    print("audio ok", round(N / SR, 2), "s")


if __name__ == "__main__":
    main()
