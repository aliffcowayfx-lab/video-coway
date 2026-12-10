#!/usr/bin/env python3
"""Sound design: synthesised SFX + a soft, warm music bed, ducked under the voiceover.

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
DUR = 99.5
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


def ding():
    t = tt(1.2)
    return (np.sin(2 * np.pi * 1318.5 * t) * np.exp(-t * 4) + 0.6 * np.sin(2 * np.pi * 1975.5 * t) * np.exp(-t * 5)
            + 0.5 * np.sin(2 * np.pi * 1046.5 * (t - 0.12)) * np.exp(-np.maximum(0, t - 0.12) * 4) * (t > 0.12))


def beep(n=2):
    out = np.zeros(int(SR * 0.6))
    for i in range(n):
        t = tt(0.14)
        s = np.sign(np.sin(2 * np.pi * 440 * t)) * 0.3 + np.sin(2 * np.pi * 554 * t) * 0.5
        place(out, s * np.minimum(1, (0.14 - t) / 0.03), i * 0.2)
    return lowpass(out, 3000)


def shaker():
    t = tt(0.08)
    x = rng.standard_normal(len(t))
    x -= lowpass(x, 4000)
    return x * np.exp(-t * 60)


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



# chords as MIDI notes
C, G, AM, F, EM, DM = [48, 52, 55], [43, 47, 50], [45, 48, 52], [41, 45, 48], [40, 43, 47], [38, 41, 45]
WARM = [C, G, AM, F]
SOFT = [AM, F, C, G]
BAR = 2.5
# (start, end, progression, arpeggio density 0..2, drums)
SECTIONS = [(0.0, 13.9, WARM, 1, False), (13.9, 21.1, SOFT, 0, False), (21.1, 38.2, WARM, 1, False),
            (38.2, 43.9, WARM, 1, False), (43.9, 54.1, SOFT, 0, False), (54.1, 72.4, WARM, 1, False),
            (72.4, 97.5, WARM, 2, True)]


def music():
    out = np.zeros(N)
    for s0, s1, prog_, dens, drums in SECTIONS:
        k = 0
        while s0 + k * BAR < s1 - 0.3:
            st = s0 + k * BAR
            ch = prog_[k % 4]
            d = min(BAR + 0.5, s1 - st + 0.6)
            for m in ch:
                place(out, pad_note(nfreq(m), d), st, 0.08)
            place(out, pluck(nfreq(ch[0] - 12), 2.2), st, 0.22)
            if dens >= 1:
                arp = [ch[0], ch[1], ch[2], ch[1], ch[0] + 12, ch[2], ch[1], ch[2]]
                for i, m in enumerate(arp):
                    if st + i * BAR / 8 < s1:
                        place(out, pluck(nfreq(m + 12)), st + i * BAR / 8, 0.12 if i % 4 == 0 else 0.08)
            if dens >= 2:
                for i in range(16):
                    if st + i * BAR / 16 < s1 and i % 3 != 2:
                        place(out, pluck(nfreq(ch[i % 3] + 24), 0.4), st + i * BAR / 16, 0.035)
            if drums and st >= 79.5:
                for b in range(4):
                    place(out, thump(0.3, 58), st + b * BAR / 4, 0.4 if b % 2 == 0 else 0.25)
                    place(out, shaker(), st + b * BAR / 4 + BAR / 8, 0.15)
            k += 1
    for m in (48, 55, 60, 64, 67):
        place(out, pad_note(nfreq(m), 2.4), 97.5, 0.09)
        place(out, pluck(nfreq(m + 12), 2.0), 97.5, 0.1)
    return lowpass(out, 6500)


# ------------------------------------------------------------------ events (match render.py timings)
SCENE_CUTS = [9.4, 13.9, 17.5, 21.1, 26.7, 33.1, 38.2, 43.9, 48.3, 54.1, 58.1, 62.0, 72.4, 79.5, 83.0, 87.1,
              92.1, 95.6]
WHOOSH = SCENE_CUTS + [1.0, 27.0, 39.35, 93.0]
POPS = [0.0, 1.78, 2.12, 2.5, 3.6, 5.4, 6.55, 8.58, 9.45, 10.18, 11.15, 22.36, 23.14, 24.62, 25.34, 26.75,
        30.1, 32.3, 34.25, 37.3, 40.45, 42.15, 42.88, 48.4, 51.45, 55.0, 56.9, 59.86, 64.4, 69.45, 71.26,
        72.45, 73.4, 74.4, 77.2, 80.55, 82.2, 92.1, 94.6, 96.0] + [88.9 + i * 0.1 for i in range(4)] \
    + [94.1 + i * 0.12 for i in range(5)] + [87.15 + i * 0.12 for i in range(4)]
LAND = [22.2, 59.75, 74.7, 77.5]
STAMP = [(5.84, 0.6), (20.4, 0.6), (49.5, 0.7), (52.6, 0.7), (84.05, 1.0)]
SHIMMER = [(22.3, 84), (32.12, 79), (59.9, 84), (90.7, 79), (96.0, 84)]
TICKS = [23.29, 24.77, 25.49]


def sfx():
    out = np.zeros(N)
    w = whoosh()
    for t in WHOOSH:
        place(out, w, t - 0.15, 0.28)
    for i, t in enumerate(POPS):
        place(out, pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), t, 0.22)
    im = impact()
    for t in LAND:
        place(out, thump(0.4, 70), t, 0.8)
        place(out, pop(0.08, 900, 300), t, 0.2)
    for t, g in STAMP:
        place(out, im, t, 0.4 * g)
    for t, r in SHIMMER:
        place(out, shimmer(r), t, 0.33)
    for t in TICKS:
        place(out, tick(), t, 0.3)
        place(out, pop(0.06, 1200, 1600), t, 0.15)
    place(out, ding(), 2.02, 0.35)
    place(out, beep(), 93.7, 0.25)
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
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd *= fade
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(REPO, "output")
    os.makedirs(out, exist_ok=True)
    write_wav(os.path.join(out, "_mix.wav"), mixd)
    write_wav(os.path.join(out, "_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_mix.wav, output/_voice.wav")


if __name__ == "__main__":
    main()
