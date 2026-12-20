#!/usr/bin/env python3
"""Cheerful music bed + SFX, synthesised from code (no copyrighted audio), mixed with the
clip's own clatter. Writes output/_mix.wav. Timing matches TIMELINE in render.py.

    python3 sound.py
"""
import os
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
BPM = 120
BEAT = 60 / BPM
DUR = 18.0
N = int(SR * DUR)
rng = np.random.default_rng(7)

# where things happen (seconds, final timeline) - keep in step with render.py
POPS = [0.25, 0.85, 3.0, 3.6, 5.5, 8.15, 8.9, 11.25, 11.4, 12.2, 12.6, 13.4, 15.05, 15.25, 15.8]
WHOOSH = [7.75, 10.8, 11.45, 11.75, 14.8]
DING = [16.0]
CLIP_IN, CLIP_SRC = 0.0, [(0.0, 2.5, 1.0), (2.5, 6.6, 4.1 / 5.5)]  # (src a, src b, speed)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += sig[: j - i] * gain


def nf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def pluck(f, d=0.9, bright=0.5):
    """Karplus-Strong string, ukulele-ish."""
    n = int(SR * d)
    p = max(2, int(SR / f))
    buf = rng.uniform(-1, 1, p)
    out = np.empty(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = 0.996 * (bright * buf[i % p] + (1 - bright) * buf[(i + 1) % p])
    return out * np.minimum(1, tt(d) / 0.004)


def bell(f, d=1.2):
    t = tt(d)
    env = np.exp(-t * 3.5)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 8)) * env


def kick():
    t = tt(0.35)
    f = 50 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def clap():
    t = tt(0.25)
    x = rng.standard_normal(len(t))
    x = np.diff(x, prepend=0)
    return x * np.exp(-t * 22) * 0.5


def shaker():
    t = tt(0.07)
    x = np.diff(rng.standard_normal(len(t)), prepend=0)
    return x * np.exp(-t * 60) * 0.25


def pop():
    t = tt(0.12)
    f = 400 + 1400 * np.exp(-t * 40)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 35)


def whoosh(d=0.5):
    t = tt(d)
    x = rng.standard_normal(len(t))
    shape = np.sin(np.pi * t / d) ** 2
    # crude rising band: mix of differenced noise with growing weight
    hi = np.diff(x, prepend=0)
    w = t / d
    return (x * (1 - w) * 0.3 + hi * w * 0.6) * shape


def music():
    out = np.zeros(N)
    # C  G  Am  F  (bar = 4 beats = 2 s)
    chords = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]
    roots = [36, 43, 45, 41]
    melody = [72, 74, 76, 79, 76, 74, 72, None, 71, 72, 74, 71, 67, None, 69, 71,
              72, 76, 74, 72, 69, None, 72, 74, 72, 69, 65, 67, 69, None, 72, None]
    nbars = int(DUR / (4 * BEAT)) + 1
    for b in range(nbars):
        t0 = b * 4 * BEAT
        ch = chords[b % 4]
        # ukulele strum on 8ths: down-up pattern
        for e in range(8):
            ts = t0 + e * BEAT / 2
            notes = ch if e % 2 == 0 else ch[::-1]
            g = 0.22 if e in (0, 3, 4, 6) else 0.12
            for k, m in enumerate(notes):
                place(out, pluck(nf(m + 12), 0.6, 0.55), ts + k * 0.008, g)
        # bass
        for e in (0, 1.5, 2, 3):
            place(out, np.sin(2 * np.pi * nf(roots[b % 4]) * tt(0.45)) * np.exp(-tt(0.45) * 5), t0 + e * BEAT, 0.5)
        # drums (start after the hook)
        if t0 >= 2.0:
            for q in range(4):
                place(out, kick(), t0 + q * BEAT, 0.7)
                if q % 2 == 1:
                    place(out, clap(), t0 + q * BEAT, 0.35)
            for e in range(8):
                place(out, shaker(), t0 + e * BEAT / 2, 0.5 if e % 2 else 0.25)
    # bell melody in 8ths from bar 2
    for i in range(int((DUR - 2.0) / (BEAT / 2))):
        m = melody[i % len(melody)]
        if m is not None:
            place(out, bell(nf(m + 12), 0.8), 2.0 + i * BEAT / 2, 0.12)
    return out


def clip_audio():
    """The clip's own clatter, retimed exactly like the picture (0-2.5 s at 1x, then slow)."""
    src = os.path.join(HERE, "assets", "klip-asal.mp4")
    out = np.zeros(N)
    t = 0.0
    for a, b, sp in CLIP_SRC:
        af = f"atrim={a}:{b},asetpts=PTS-STARTPTS" + (f",atempo={sp:.4f}" if sp != 1 else "")
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-af", af, "-ac", "1", "-ar", str(SR),
                              "-f", "f32le", "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32).astype(float)
        place(out, x, t)
        t += (b - a) / sp
    # fade the tail so it doesn't cut
    i0, i1 = int((t - 0.4) * SR), int(t * SR)
    out[i0:i1] *= np.linspace(1, 0, i1 - i0)
    out[i1:] = 0
    return out


def main():
    mus = music()
    sfx = np.zeros(N)
    for p in POPS:
        place(sfx, pop(), p, 0.35)
    for w in WHOOSH:
        place(sfx, whoosh(), w, 0.5)
    for d in DING:
        place(sfx, bell(nf(84), 1.5) + bell(nf(91), 1.5) * 0.6, d, 0.35)
    clip = clip_audio()
    clip = clip / (np.abs(clip).max() + 1e-9)
    # duck music a little while the clatter is loud
    env = np.convolve(np.abs(clip), np.ones(4410) / 4410, mode="same")
    duck = 1 - 0.35 * np.clip(env / (env.max() + 1e-9) * 2, 0, 1)
    mus = mus / (np.abs(mus).max() + 1e-9)
    mix = 0.55 * mus * duck + 0.6 * clip + sfx
    # fade in / out
    fi, fo = int(0.05 * SR), int(1.2 * SR)
    mix[:fi] *= np.linspace(0, 1, fi)
    mix[-fo:] *= np.linspace(1, 0, fo) ** 1.5
    mix = mix / np.abs(mix).max() * 0.9
    st = np.stack([mix, mix], 1).astype(np.float32)
    os.makedirs(os.path.join(HERE, "output"), exist_ok=True)
    path = os.path.join(HERE, "output", "_mix.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", path],
                   input=st.tobytes(), check=True)
    print("wrote", path)


if __name__ == "__main__":
    main()
