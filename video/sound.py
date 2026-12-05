#!/usr/bin/env python3
"""Sound design for the video: synthesised SFX + soft music bed, ducked under the voiceover.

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
DUR = 60.0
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


SAD = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]       # Am F C G
LIFT = [[48, 52, 55], [55, 59, 62], [57, 60, 64], [53, 57, 60]]      # C G Am F


def music():
    out = np.zeros(N)
    # tense low drone for the hook / "cerita sebenar"
    t = tt(4.6)
    drone = (np.sin(2 * np.pi * 55 * t) + 0.5 * np.sin(2 * np.pi * 82.4 * t)) * np.minimum(1, t / 0.3) \
        * np.minimum(1, (4.6 - t) / 1.0).clip(0)
    place(out, drone, 0.0, 0.3)
    # emotional story: pad + piano-ish arpeggio (4.35 - 44.4)
    bar = 2.4
    t0, t1 = 4.35, 44.4
    k = 0
    while t0 + k * bar < t1:
        st = t0 + k * bar
        ch = SAD[k % 4]
        for m in ch:
            place(out, pad_note(nfreq(m - 12), bar + 0.6), st, 0.10)
        if st >= 10.4:
            arp = [ch[0], ch[1], ch[2], ch[0] + 12, ch[2], ch[1], ch[0] + 12, ch[2]]
            for i, m in enumerate(arp):
                place(out, pluck(nfreq(m + 12)), st + i * bar / 8, 0.16 if i % 4 == 0 else 0.11)
        k += 1
    # uplifting CTA (44.4 - 60): brighter chords, soft kick, sixteenth plucks
    st0, bar = 44.4, 2.4
    beat = bar / 4
    k = 0
    while st0 + k * bar < 59.0:
        st = st0 + k * bar
        ch = LIFT[k % 4]
        for m in ch:
            place(out, pad_note(nfreq(m), bar + 0.6), st, 0.09)
        place(out, pluck(nfreq(ch[0] - 12), 2.0), st, 0.25)
        for b in range(4):
            if st >= 46.6:
                place(out, thump(0.3, 55), st + b * beat, 0.55)
            for s in range(4):
                if st >= 48.08:
                    m = ch[(b + s) % 3] + 24
                    place(out, pluck(nfreq(m), 0.5), st + b * beat + s * beat / 4, 0.07)
        k += 1
    # final ringing chord
    for m in (48, 55, 60, 64, 67):
        place(out, pad_note(nfreq(m), 2.4), 57.8, 0.1)
        place(out, pluck(nfreq(m + 12), 2.2), 57.6, 0.12)
    return lowpass(out, 6000)


# ------------------------------------------------------------------ events (match render.py timings)
WHOOSH = [1.55, 4.15, 10.3, 13.25, 20.35, 24.65, 33.6, 40.1, 44.2, 49.35, 54.15, 31.45, 36.8]
IMPACT = [(0.0, 0.5), (0.62, 1.0), (2.94, 1.0), (8.48, 0.8), (35.46, 0.7), (37.66, 0.8), (48.08, 1.0)]
POPS = ([5.68 + 0.2 * i for i in range(9)] + [9.48, 10.55, 12.22, 13.62, 14.58, 16.04, 18.3, 19.02, 21.86,
        22.4, 23.15, 28.44, 31.6, 34.0, 34.78, 35.78, 37.02, 38.5, 40.4, 40.54, 42.72, 44.6, 46.24, 46.64,
        49.6, 49.74, 50.8, 52.1, 53.34, 54.4, 54.58, 56.18, 56.92, 57.6, 12.0, 25.08, 26.56, 1.78, 4.48])
CLINK = [x + 0.34 for x in [21.86, 22.16, 22.4, 22.55, 22.7, 22.88, 23.05]]
TICKS = ([10.72 + i * 0.115 for i in range(7)] + [23.5 + i * 0.13 for i in range(6)]
         + [37.02 + i * 0.12 for i in range(13)] + [38.6 + i * 0.5 for i in range(4)])
HEART = [38.38, 42.88, 43.24, 43.52, 43.76] + [16.74 + i * 0.625 for i in range(2)]
SHIMMER = [(25.98, 84), (30.68, 79), (44.0, 84), (57.6, 79)]
TAPS = [54.95, 56.6]


def sfx():
    out = np.zeros(N)
    w = whoosh()
    for t in WHOOSH:
        place(out, w, t, 0.32)
    im = impact()
    for t, g in IMPACT:
        place(out, im, t, 0.55 * g)
    for i, t in enumerate(POPS):
        place(out, pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), t, 0.22)
    for t in CLINK:
        place(out, clink(), t, 0.4)
    for t in TICKS:
        place(out, tick(), t, 0.16)
    hb = heartbeat()
    for t in HEART:
        place(out, hb, t, 0.6)
    for t, r in SHIMMER:
        place(out, shimmer(r), t, 0.35)
    for t in TAPS:
        place(out, tick(), t, 0.3)
        place(out, pop(0.07, 900, 600), t + 0.01, 0.25)
    place(out, riser(1.45), 46.63, 0.3)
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
