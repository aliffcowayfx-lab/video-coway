#!/usr/bin/env python3
"""Sound design for "Hadiah untuk Mak": synthesised SFX + soft music bed, ducked under the voiceover.

    python3 video/sound.py            -> output/_mix.wav       (voice + music + sfx)
                                      -> output/_voice.wav     (voice only, padded)
Everything here is generated from scratch (no third-party audio), so it is safe to post.
"""
import os
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SR = 44100
DUR = 96.0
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


TENDER = [[53, 57, 60], [48, 52, 55], [57, 60, 64], [55, 59, 62]]    # F C Am G
LIFT = [[48, 52, 55], [55, 59, 62], [57, 60, 64], [53, 57, 60]]      # C G Am F


def tender(out, t0, t1, bar=2.6, arp_from=None, gain=1.0):
    k = 0
    while t0 + k * bar < t1:
        st = t0 + k * bar
        ch = TENDER[k % 4]
        for m in ch:
            place(out, pad_note(nfreq(m - 12), bar + 0.6), st, 0.10 * gain)
        place(out, pluck(nfreq(ch[0] - 12), 2.4), st, 0.18 * gain)
        if arp_from is None or st >= arp_from:
            arp = [ch[0], ch[1], ch[2], ch[0] + 12, ch[2] + 12, ch[2], ch[1], ch[0] + 12]
            for i, m in enumerate(arp):
                if st + i * bar / 8 < t1:
                    place(out, pluck(nfreq(m + 12)), st + i * bar / 8, (0.15 if i % 4 == 0 else 0.10) * gain)
        k += 1


def bright(out, t0, t1, bar=2.4, beat_from=None):
    beat = bar / 4
    k = 0
    while t0 + k * bar < t1:
        st = t0 + k * bar
        ch = LIFT[k % 4]
        for m in ch:
            place(out, pad_note(nfreq(m), bar + 0.6), st, 0.09)
        place(out, pluck(nfreq(ch[0] - 12), 2.0), st, 0.25)
        for b in range(4):
            if beat_from is not None and st >= beat_from:
                place(out, thump(0.3, 55), st + b * beat, 0.45)
            for s in range(2):
                m = ch[(b + s) % 3] + 24
                place(out, pluck(nfreq(m), 0.6), st + b * beat + s * beat / 2, 0.07)
        k += 1


def music():
    out = np.zeros(N)
    tender(out, 0.0, 41.3, arp_from=12.2)            # the story
    bright(out, 41.56, 75.3, beat_from=57.48)         # the product, range and service
    tender(out, 75.44, 84.3, gain=0.9)                # "Ingat..."
    bright(out, 84.66, 90.6, beat_from=85.41)         # closing
    for m in (48, 55, 60, 64, 67):                    # final ringing chord
        place(out, pad_note(nfreq(m), 2.6), 90.4, 0.1)
        place(out, pluck(nfreq(m + 12), 2.4), 90.3, 0.12)
    for m in (48, 52, 55, 60):                        # soft bed under the contact card
        place(out, pad_note(nfreq(m), 5.6), 92.2, 0.08)
    for i, m in enumerate((72, 76, 79, 84, 79, 76, 72, 67)):
        place(out, pluck(nfreq(m), 1.2), 92.4 + i * 0.4, 0.06)
    return lowpass(out, 6000)


# ------------------------------------------------------------------ events (match render.py timings)
WHOOSH = [1.0, 4.45, 12.7, 15.8, 22.9, 27.7, 35.5, 41.3, 47.2, 50.2, 57.3, 61.9, 70.4, 75.3, 84.2]
IMPACT = [(0.0, 0.5), (12.2, 1.0), (37.42, 0.7), (41.56, 1.0), (49.86, 0.5), (84.66, 0.8)]
POPS = [0.6, 0.74, 1.74, 1.89, 2.04, 4.04, 4.62, 6.08, 9.68, 9.86, 13.42, 13.76, 15.38, 19.38, 21.01, 21.98,
        26.8, 28.19, 29.06, 30.92, 34.14, 36.05, 36.4, 39.06, 42.34, 42.82, 43.24, 44.74, 45.4, 46.64, 49.58,
        50.36, 51.52, 55.4, 57.48, 58.62, 59.04, 59.86, 61.22, 62.1, 62.39, 62.66, 63.6, 64.4, 65.7, 66.9,
        68.18, 69.56, 70.89, 71.72, 73.0, 75.44, 76.1, 78.44, 79.12, 82.46, 83.0, 85.41, 86.08, 87.02, 87.9,
        88.92, 90.6, 90.8, 91.1, 91.4]
TICKS = [15.98 + i * 0.25 for i in range(13)] + [28.19 + i * 0.06 for i in range(4)] \
    + [37.42 + i * 0.07 for i in range(9)]
CHIMES = [71.14, 71.97, 73.25]
HEART = [6.08, 53.6, 54.2]
SHIMMER = [(12.2, 84), (27.34, 79), (38.74, 84), (41.56, 79), (47.86, 84), (56.48, 79), (81.86, 84), (89.87, 79)]
BUBBLES = [44.74 + i * 0.11 for i in range(10)]
TAPS = [92.0, 93.6, 95.2]


def sfx():
    out = np.zeros(N)
    w = whoosh()
    for t in WHOOSH:
        place(out, w, t, 0.3)
    im = impact()
    for t, g in IMPACT:
        place(out, im, t, 0.55 * g)
    for i, t in enumerate(POPS):
        place(out, pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), t, 0.22)
    for i, t in enumerate(BUBBLES):
        place(out, pop(0.05, 900 + 120 * (i % 4), 1900 + 200 * (i % 3)), t, 0.1)
    for t in TICKS:
        place(out, tick(), t, 0.14)
    for t in CHIMES:
        place(out, bell(nfreq(88), 0.9), t, 0.25)
        place(out, bell(nfreq(95), 0.9), t + 0.08, 0.2)
    hb = heartbeat()
    for t in HEART:
        place(out, hb, t, 0.6)
    for t, r in SHIMMER:
        place(out, shimmer(r), t, 0.35)
    for t in TAPS:
        place(out, tick(), t, 0.3)
        place(out, pop(0.07, 900, 600), t + 0.01, 0.25)
    place(out, riser(1.45), 40.11, 0.3)
    return out


def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(PROJ, "assets", "voiceover.mp3"),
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
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd *= fade
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(PROJ, "output")
    os.makedirs(out, exist_ok=True)
    write_wav(os.path.join(out, "_mix.wav"), mixd)
    write_wav(os.path.join(out, "_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_mix.wav, output/_voice.wav")


if __name__ == "__main__":
    main()
