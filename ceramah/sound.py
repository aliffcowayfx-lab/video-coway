#!/usr/bin/env python3
"""Sound design for the ceramah video: a synthesised music bed (frame drum + pads in a Hijaz
flavour, 92 BPM) and SFX on the key words, ducked under the talk.

    python3 ceramah/sound.py   -> output/_ceramah_mix.wav    (voice + music + sfx)
                               -> output/_ceramah_voice.wav  (voice only, padded)
Everything except the voice is generated here (no third-party audio).
"""
import os
import subprocess

import numpy as np
from scipy.signal import lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
AUDIO = os.path.join(REPO, "assets", "ceramah-buat-baik.mp3")
SR = 44100
DUR = 56.0
N = int(SR * DUR)
BEAT = 60.0 / 92.0
rng = np.random.default_rng(5)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    if i >= len(buf) or i + len(sig) <= 0:
        return
    s0 = max(0, -i)
    i = max(0, i)
    j = min(len(buf), i + len(sig) - s0)
    buf[i:j] += sig[s0:s0 + j - i] * gain


def lp(x, cutoff):
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    return lfilter([a], [1, a - 1], x)


def hp(x, cutoff):
    return x - lp(x, cutoff)


def lp_sweep(x, c0, c1):
    """Low-pass whose cutoff moves from c0 to c1 (processed in short blocks)."""
    out = np.empty_like(x)
    blk = 512
    zi = np.zeros(1)
    nb = max(1, len(x) // blk + 1)
    for b in range(nb):
        seg = x[b * blk:(b + 1) * blk]
        if not len(seg):
            break
        f = c0 + (c1 - c0) * (b / nb)
        a = 1 - np.exp(-2 * np.pi * f / SR)
        y, zi = lfilter([a], [1, a - 1], seg, zi=zi * 1)
        out[b * blk:b * blk + len(seg)] = y
    return out


def nfreq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


# ------------------------------------------------------------------ SFX
def whoosh(d=0.5, up=True):
    t = tt(d)
    shape = np.sin(np.pi * t / d) ** 2
    x = lp_sweep(rng.standard_normal(len(t)), 400 if up else 6000, 6000 if up else 400)
    return norm(hp(x, 200)) * shape


def impact(d=1.6, big=1.0):
    t = tt(d)
    f = 36 + 60 * np.exp(-t * 8)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * (2.6 / big))
    nz = norm(lp(rng.standard_normal(len(t)), 3000)) * np.exp(-t * 22)
    tail = norm(lp(rng.standard_normal(len(t)), 900)) * np.exp(-t * 3) * 0.25 * big
    return np.tanh(1.7 * (sub + 0.9 * nz + tail)) * 0.9


def pop(d=0.09, f0=420, f1=1150):
    t = tt(d)
    f = f0 + (f1 - f0) * (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45)


def clink(base=2350):
    t = tt(0.45)
    return 0.6 * sum(np.sin(2 * np.pi * base * r * t + rng.uniform(0, 6)) * np.exp(-t * k) / i
                     for i, (r, k) in enumerate([(1, 14), (1.58, 18), (2.18, 24), (2.81, 30)], 1))


def clank():
    """Metal padlock / chain hit."""
    t = tt(0.8)
    ring = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, k in [(523, 7), (1187, 9), (1840, 12), (2710, 16)])
    nz = norm(hp(rng.standard_normal(len(t)), 1500)) * np.exp(-t * 40)
    return norm(ring * 0.5 + nz) * 0.9


def stamp_thud():
    t = tt(0.35)
    body = np.sin(2 * np.pi * 95 * t * (1 - 0.4 * t)) * np.exp(-t * 18)
    slap = norm(lp(rng.standard_normal(len(t)), 2500)) * np.exp(-t * 60)
    return norm(body + 0.8 * slap)


def crack():
    t = tt(0.6)
    out = norm(hp(rng.standard_normal(len(t)), 900)) * np.exp(-t * 12) * 0.6
    for k in range(9):
        place(out, norm(hp(rng.standard_normal(int(SR * 0.012)), 2000)), rng.uniform(0, 0.25), 0.8)
    return out


def bell(f, d=1.8):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 3)) * np.exp(-t * 3.2)


def shimmer(root=86, steps=(0, 4, 7, 12, 16, 19)):
    out = np.zeros(int(SR * 2.4))
    for i, m in enumerate(steps):
        place(out, bell(nfreq(root + m)), i * 0.06, 0.3)
    return out


def riser(d):
    t = tt(d)
    nz = lp_sweep(rng.standard_normal(len(t)), 200, 7000)
    tone = np.sin(2 * np.pi * np.cumsum(150 + 650 * (t / d) ** 2) / SR)
    return (0.7 * norm(nz) + 0.3 * tone) * (t / d) ** 2


def buzz(d):
    t = tt(d)
    flick = (np.sin(2 * np.pi * 7 * t) > -0.2).astype(float)
    return np.sign(np.sin(2 * np.pi * 120 * t)) * 0.3 * lp(flick, 60)


def tick():
    t = tt(0.03)
    return rng.standard_normal(len(t)) * np.exp(-t * 300) * 0.5 + np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 200)


# ------------------------------------------------------------------ music
def doum():
    t = tt(0.5)
    return np.sin(2 * np.pi * 68 * t * (1 - 0.25 * t)) * np.exp(-t * 9) + \
        0.2 * norm(lp(rng.standard_normal(len(t)), 400)) * np.exp(-t * 30)


def tek():
    t = tt(0.15)
    return 0.55 * norm(hp(rng.standard_normal(len(t)), 2500)) * np.exp(-t * 45) + \
        0.35 * np.sin(2 * np.pi * 640 * t) * np.exp(-t * 50)


def shaker():
    t = tt(0.07)
    return norm(hp(rng.standard_normal(len(t)), 5000)) * np.sin(np.pi * t / 0.07) ** 2 * 0.25


def pad_note(f, d, bright=1.0):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * (1 + det) * t + k) / k ** (2.2 - 0.6 * bright)
            for k in range(1, 6) for det in (-0.003, 0.003))
    env = np.minimum(1, t / 0.6) * np.minimum(1, (d - t) / 0.8).clip(0)
    return s * env


def pluck(f, d=1.2):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * t) * np.exp(-t * (3 + 2.2 * k)) / k ** 1.3 for k in range(1, 7))
    return s * np.minimum(1, t / 0.003)


# D Hijaz: D Eb F# G A Bb C  (midi 62 63 66 67 69 70 72)
HIJAZ = [62, 63, 66, 67, 69, 70, 72, 74]
DARK = [[50, 57, 62, 66], [51, 58, 63, 67], [50, 57, 62, 66], [48, 55, 60, 63]]   # D, Eb, D, Cm
BRIGHT = [[50, 57, 62, 66], [55, 62, 67, 70], [48, 55, 60, 64], [50, 57, 62, 66]]  # D, Gm, C, D
SECTIONS = [  # start, end, mood
    (0.0, 22.6, "dark"), (23.4, 30.2, "bright"), (30.2, 40.75, "dark"), (40.75, 46.55, "bright"),
    (46.55, 48.1, "drop"), (48.1, 52.8, "dark"), (52.8, 55.8, "bright"),
]


def music():
    out = np.zeros(N)
    bar = BEAT * 4
    for s0, s1, mood in SECTIONS:
        k0 = int(np.ceil(s0 / bar - 1e-6))
        k = k0
        while k * bar < s1:
            st = k * bar
            prog = (DARK if mood != "bright" else BRIGHT)[k % 4]
            d = min(bar + 0.8, s1 - st + 0.8)
            for m in prog:
                place(out, pad_note(nfreq(m - 12 if m > 55 else m), d, 1.0 if mood == "bright" else 0.6), st,
                      0.05 if mood != "drop" else 0.03)
            if mood != "drop":
                place(out, pad_note(nfreq(prog[0] - 12), d, 0.3), st, 0.12)  # bass
                for b in range(4):  # frame drum: doum . tek doum | tek . tek .
                    bt = st + b * BEAT
                    if bt >= s1:
                        break
                    if b in (0, 2):
                        place(out, doum(), bt, 0.32)
                    if b in (1, 3):
                        place(out, tek(), bt, 0.18)
                    place(out, tek(), bt + BEAT * 0.5, 0.07)
                    for q in (0.25, 0.75):
                        place(out, shaker(), bt + BEAT * q, 0.35)
                # Hijaz plucked melody, one note per beat
                for b in range(4):
                    bt = st + b * BEAT
                    if bt >= s1:
                        break
                    m = HIJAZ[(k * 3 + b * (2 if mood == "bright" else 1) + (b == 3) * 2) % len(HIJAZ)]
                    place(out, pluck(nfreq(m + (12 if mood == "bright" else 0))), bt, 0.06)
            k += 1
    return out


def sfx():
    out = np.zeros(N)
    for ts in [2.45, 7.15, 10.0, 12.7, 17.2, 23.4, 30.2, 35.3, 39.2, 40.75, 48.1, 52.8]:  # scene changes
        place(out, whoosh(0.5), ts - 0.32, 0.35)
    for ts in [4.03, 9.0, 10.07, 10.85, 16.24, 20.32, 21.34, 27.6, 28.26, 33.71, 35.38, 46.9]:  # word slams
        place(out, whoosh(0.32), ts - 0.2, 0.22)
        place(out, impact(0.6, 0.4), ts, 0.22)
    for ts, g, big in [(0.55, 0.7, 1.0), (1.85, 0.4, 0.6), (6.42, 0.6, 1.0), (22.6, 0.95, 1.6), (29.0, 0.9, 1.6),
                       (45.5, 0.5, 1.0), (52.9, 0.8, 1.4)]:
        place(out, impact(1.8, big), ts, g)
    for ts in [0.76, 1.22, 2.5, 3.22, 3.6, 9.0, 9.47, 12.85, 14.52, 15.4, 15.7, 17.3, 18.78, 36.06, 37.77, 54.3]:
        place(out, pop(), ts, 0.28)
    for i, ts in enumerate([4.45, 4.53, 4.61, 25.6]):
        place(out, pop(0.08, 900, 400), ts, 0.22)
    place(out, crack(), 6.42, 0.6)
    place(out, clank(), 7.38, 0.55)
    place(out, clank(), 34.36, 0.6)
    for i in range(4):
        place(out, clink(2350 + i * 140), 7.3 + i * 0.07, 0.18)
    for i in range(3):
        place(out, clink(2600 + i * 200), 37.89 + i * 0.08, 0.2)
    for ts in [17.73, 32.36, 38.7, 38.85]:
        place(out, stamp_thud(), ts + 0.05, 0.75)
    for i in range(14):  # chain rattle
        place(out, clink(1800 + rng.uniform(-300, 600)), 33.71 + i * 0.035, 0.09)
    place(out, buzz(1.0), 20.3, 0.06)
    place(out, shimmer(86), 10.15, 0.5)
    place(out, shimmer(81), 12.41, 0.35)
    place(out, shimmer(88), 27.83, 0.5)
    place(out, shimmer(93), 29.0, 0.6)
    place(out, shimmer(86, (0, 7, 12)), 39.49, 0.5)
    place(out, shimmer(86), 45.5, 0.6)
    place(out, shimmer(88, (0, 4, 7, 12)), 50.07, 0.35)
    place(out, shimmer(86), 52.9, 0.6)
    place(out, riser(1.4), 27.6, 0.3)
    place(out, riser(0.9), 21.7, 0.25)
    for i, ts in enumerate([42.5, 43.34, 44.1, 44.75, 44.85, 44.95]):
        place(out, pop(0.1, 500 + i * 80, 1300 + i * 80), ts, 0.3)
    for i in range(10):
        place(out, tick(), 48.23 + i * 0.035, 0.25)
    return out


def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", AUDIO, "-ac", "1", "-ar", str(SR),
                          "-af", "highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[:min(N, len(v))] = v[:N]
    return out


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    st = np.stack([x, x], -1)
    pcm = (st * 32767).astype(np.int16).tobytes()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    path], input=pcm, check=True)


def main():
    voice = load_voice()
    voice = voice / (np.abs(voice).max() + 1e-9) * 0.8
    # sidechain: smooth voice envelope ducks the music
    env = lp(np.abs(voice), 4.0)
    env = env / (np.percentile(env, 95) + 1e-9)
    duck = 1 - 0.6 * np.clip(env, 0, 1)
    m = music() * duck * 0.24
    fx = sfx()
    fade = np.ones(N)
    fl = int(SR * 1.2)
    fade[-fl:] = np.linspace(1, 0, fl)
    mix = (voice + m + fx * 0.45) * fade
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.95
    out_dir = os.path.join(REPO, "output")
    os.makedirs(out_dir, exist_ok=True)
    write_wav(os.path.join(out_dir, "_ceramah_mix.wav"), mix)
    write_wav(os.path.join(out_dir, "_ceramah_voice.wav"), voice * fade)
    print("audio ->", out_dir)


if __name__ == "__main__":
    main()
