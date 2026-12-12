#!/usr/bin/env python3
"""Sound design for the refrigerator video: synthesised SFX + soft music bed, ducked under the voiceover.

    python3 video/sound.py            -> output/_mix.wav       (voice + music + sfx)
                                      -> output/_voice.wav     (voice only, padded)
Everything here is generated from scratch (no third-party audio), so it is safe to post.
"""
import os
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SR = 44100
DUR = 48.5
N = int(SR * DUR)
rng = np.random.default_rng(1)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def lowpass(x, cutoff):
    """One-pole low-pass; cutoff may be an array (time-varying)."""
    cutoff = np.broadcast_to(np.asarray(cutoff, float), x.shape)
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    v = 0.0
    for i in range(len(x)):
        v += a[i] * (x[i] - v)
        y[i] = v
    return y


def nfreq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


# ------------------------------------------------------------------ SFX
def whoosh(d=0.55):
    t = tt(d)
    shape = np.sin(np.pi * t / d) ** 2
    cut = 300 + 5000 * np.sin(np.pi * t / d) ** 1.5
    x = lowpass(rng.standard_normal(len(t)), cut)
    x -= lowpass(x, 180)
    return x * shape / (np.abs(x).max() + 1e-9)


def impact(d=1.1):
    t = tt(d)
    f = 38 + 50 * np.exp(-t * 9)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    nz = lowpass(rng.standard_normal(len(t)), 2500) * np.exp(-t * 28)
    return np.tanh(1.6 * (sub + 0.9 * nz / (np.abs(nz).max() + 1e-9))) * 0.9


def pop(d=0.09, f0=480, f1=1150):
    t = tt(d)
    f = f0 + (f1 - f0) * (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45)


def clink():
    t = tt(0.4)
    out = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t * k) / i
              for i, (f, k) in enumerate([(2350, 14), (3720, 18), (5130, 24), (6610, 30)], 1))
    return out * 0.6


def tick():
    t = tt(0.03)
    return rng.standard_normal(len(t)) * np.exp(-t * 300) * 0.6 + np.sin(2 * np.pi * 2600 * t) * np.exp(-t * 200)


def thump(d=0.35, f=62):
    t = tt(d)
    return np.sin(2 * np.pi * f * t * (1 - 0.3 * t)) * np.exp(-t * 14)


def heartbeat():
    out = np.zeros(int(SR * 0.6))
    place(out, thump(), 0)
    place(out, thump() * 0.6, 0.24)
    return out


def bell(f, d=1.6):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 3)) * np.exp(-t * 3.5)


def shimmer(root=84):
    out = np.zeros(int(SR * 2.2))
    for i, m in enumerate([0, 4, 7, 12, 16]):
        place(out, bell(nfreq(root + m)), i * 0.07, 0.35)
    return out


def riser(d):
    t = tt(d)
    nz = lowpass(rng.standard_normal(len(t)), 200 + 6000 * (t / d) ** 2)
    tone = np.sin(2 * np.pi * np.cumsum(180 + 700 * (t / d) ** 2) / SR)
    return (0.7 * nz / (np.abs(nz).max() + 1e-9) + 0.25 * tone) * (t / d) ** 2


# ------------------------------------------------------------------ music
def pluck(f, d=1.4):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * t) * np.exp(-t * (2.2 + 1.8 * k)) / k ** 1.4 for k in range(1, 7))
    return s * np.minimum(1, t / 0.004)


def pad_note(f, d):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * (1 + det) * t + k) / k ** 2
            for k in range(1, 6) for det in (-0.0025, 0.0025))
    env = np.minimum(1, t / 0.5) * np.minimum(1, (d - t) / 0.6).clip(0)
    return s * env


LIFT = [[48, 52, 55], [55, 59, 62], [57, 60, 64], [53, 57, 60]]      # C G Am F
BAR = 60 / 112 * 4                                                   # 112 bpm


def music():
    out = np.zeros(N)
    # airy intro under the hook question
    for m in (60, 64, 67, 71):
        place(out, pad_note(nfreq(m), 3.6), 0.0, 0.08)
    # bright groove from the reveal (3.3) to the end
    st0 = 3.36
    beat = BAR / 4
    k = 0
    while st0 + k * BAR < DUR - 1.2:
        st = st0 + k * BAR
        ch = LIFT[k % 4]
        for m in ch:
            place(out, pad_note(nfreq(m), BAR + 0.5), st, 0.08)
        place(out, pluck(nfreq(ch[0] - 12), 2.0), st, 0.25)
        for b in range(4):
            place(out, thump(0.3, 55), st + b * beat, 0.45 if st < 41.6 else 0.6)
            for sx in range(2 if st < 41.6 else 4):
                m = ch[(b + sx) % 3] + 24
                place(out, pluck(nfreq(m), 0.5), st + b * beat + sx * beat / (2 if st < 41.6 else 4), 0.07)
        k += 1
    for m in (48, 55, 60, 64, 67):
        place(out, pad_note(nfreq(m), 2.2), DUR - 2.4, 0.1)
        place(out, pluck(nfreq(m + 12), 2.0), DUR - 2.4, 0.12)
    return lowpass(out, 6000)


# ------------------------------------------------------------------ events (match render.py timings)
WHOOSH = [3.1, 7.2, 11.5, 18.06, 23.34, 29.28, 33.56, 39.2, 41.44, 36.26, 15.1, 43.5]
IMPACT = [(0.78, 0.9), (3.78, 0.7), (5.72, 1.0), (8.14, 0.6), (11.96, 0.6), (28.6, 0.9), (35.28, 0.6),
          (40.18, 0.6), (41.64, 1.0), (44.74, 0.7)]
POPS = ([0.0, 0.32, 1.44, 2.02, 3.36, 4.14, 7.4, 9.1, 10.56, 10.68, 10.8, 10.92]
        + [11.96 + 0.13 * i for i in range(6)] + [13.72, 15.14, 15.3, 15.45, 15.76, 15.9, 17.56]
        + [18.58, 19.14, 20.22, 21.2, 21.88, 22.86, 23.54, 23.8, 24.66, 30.0, 30.38, 30.7, 32.18, 33.08,
           33.76, 35.06, 35.64, 36.82, 38.34, 38.68, 39.4, 39.74, 42.66, 43.66, 45.42])
GERMS = [31.18 + 0.03 * i for i in range(12)]
TICKS = [5.72 + i * 0.07 for i in range(12)] + [8.14 + i * 0.07 for i in range(12)] + \
        [26.46 + i * 0.1 for i in range(16)]
SHIMMER = [(17.56, 84), (25.9, 79), (31.74, 84), (40.18, 79), (44.74, 84), (45.6, 88)]
TAPS = [43.08]
STEPS = [36.3 + i * 0.26 for i in range(5)]


def sfx():
    out = np.zeros(N)
    w = whoosh()
    for t in WHOOSH:
        place(out, w, t, 0.3)
    im = impact()
    for t, g in IMPACT:
        place(out, im, t, 0.5 * g)
    for i, t in enumerate(POPS):
        place(out, pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), t, 0.22)
    for i, t in enumerate(GERMS):
        place(out, pop(0.06, 1400 + 90 * (i % 4), 500), t, 0.16)
    for t in TICKS:
        place(out, tick(), t, 0.12)
    for t, r in SHIMMER:
        place(out, shimmer(r), t, 0.33)
    for t in TAPS:
        place(out, tick(), t, 0.3)
        place(out, pop(0.07, 900, 600), t + 0.01, 0.25)
    for t in STEPS:
        place(out, thump(0.12, 120), t, 0.25)
    place(out, clink(), 37.9, 0.35)
    place(out, riser(1.0), 25.3, 0.18)
    place(out, riser(0.9), 44.0, 0.25)
    return out


def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(REPO, "assets", "voiceover.mp3"),
                          "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[: min(N, len(v))] = v[:N]
    return out


def write_wav(path, x):
    x16 = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-ac", "2", path], input=x16.tobytes(), check=True)


def main():
    voice = load_voice()
    voice *= 0.5 / (np.percentile(np.abs(voice), 99.9) + 1e-9)
    # voice envelope for ducking (fast attack, slow release)
    a = np.abs(voice)
    hop = 441
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb = np.zeros_like(blocks)
    v = 0.0
    for i, b in enumerate(blocks):
        v = b if b > v else v * 0.93
        envb[i] = v
    env = np.repeat(envb, hop)
    env = np.pad(env, (0, N - len(env)), constant_values=0)
    duck = 1 - 0.55 * np.clip(env / 0.25, 0, 1)
    m = music()
    m *= 0.16 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = sfx()
    s *= 0.32 / (np.percentile(np.abs(s), 99.9) + 1e-9)
    mixd = voice + m * duck + s * (1 - 0.3 * np.clip(env / 0.25, 0, 1))
    fade = np.ones(N)
    fade[-int(SR * 1.0):] = np.linspace(1, 0, int(SR * 1.0))
    mixd *= fade
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(REPO, "output")
    os.makedirs(out, exist_ok=True)
    write_wav(os.path.join(out, "_mix.wav"), mixd)
    write_wav(os.path.join(out, "_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_mix.wav, output/_voice.wav")


if __name__ == "__main__":
    main()
