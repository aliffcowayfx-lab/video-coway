#!/usr/bin/env python3
"""Sound design: a punchy synthesised beat + comic SFX, ducked under the voiceover.

    python3 sound.py  -> build/_mix.wav      voice + music + SFX
                      -> build/_nomusic.wav  voice + SFX (add a trending sound in the app)

Everything is generated here from code (no third-party audio). Event times match render.py.
"""
import os
import subprocess
import wave

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
SR = 44100
DUR = 60.6
N = int(SR * DUR)
rng = np.random.default_rng(7)

BEAT = 21.22 / 35          # ~99 BPM, so both drops (20.24 and 41.46) land on the beat
GRID0 = 20.24 - 33 * BEAT  # first beat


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
    b, a = signal.butter(order, min(f, SR / 2 - 100) / (SR / 2), "low")
    return signal.lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), "high")
    return signal.lfilter(b, a, x)


def bp(x, f1, f2):
    b, a = signal.butter(2, [f1 / (SR / 2), f2 / (SR / 2)], "band")
    return signal.lfilter(b, a, x)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


def noise(d):
    return rng.standard_normal(int(SR * d))


def nf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def sweep(f0, f1, d, curve=1.0):
    t = tt(d)
    f = f0 + (f1 - f0) * (t / d) ** curve
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


# ------------------------------------------------------------------ drums & instruments
def kick():
    t = tt(0.45)
    body = np.sin(2 * np.pi * np.cumsum(45 + 110 * np.exp(-t * 28)) / SR) * np.exp(-t * 7)
    click = hp(noise(0.45), 2000) * np.exp(-t * 300) * 0.4
    return np.tanh(2.2 * (body + click)) * 0.9


def snare():
    t = tt(0.32)
    nz = bp(noise(0.32), 900, 7000) * np.exp(-t * 16)
    tone = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 25)
    return norm(nz * 0.9 + tone * 0.6) * 0.8


def clap():
    out = np.zeros(int(SR * 0.3))
    for k, d in enumerate([0, 0.011, 0.022]):
        t = tt(0.3 - d)
        place(out, bp(noise(0.3 - d), 1000, 4000) * np.exp(-t * (60 if k < 2 else 14)), d)
    return norm(out) * 0.7


def hat(open_=False):
    d = 0.25 if open_ else 0.05
    t = tt(d)
    return hp(noise(d), 7000) * np.exp(-t * (14 if open_ else 90)) * 0.5


def bass808(m, d):
    t = tt(d)
    f = nf(m) * (1 + 0.5 * np.exp(-t * 40))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR)
    env = np.minimum(1, t / 0.005) * np.exp(-t * 1.2) * np.minimum(1, (d - t) / 0.03).clip(0)
    return np.tanh(2.5 * s) * env * 0.8


def pluck(m, d=0.35, bright=1.0):
    t = tt(d)
    f = nf(m)
    s = sum(np.sign(np.sin(2 * np.pi * f * k * t)) * (0.5 / k) for k in (1,)) + 0.5 * np.sin(2 * np.pi * f * 2 * t)
    s = lp(s, 1500 + 5000 * bright) * np.exp(-t * 9)
    return s * np.minimum(1, t / 0.003)


def stab(chord, d=0.5):
    out = np.zeros(int(SR * d))
    t = tt(d)
    for m in chord:
        f = nf(m)
        saw = sum(np.sin(2 * np.pi * f * k * t * (1 + det)) / k for k in range(1, 8) for det in (-0.004, 0.004))
        out += saw
    return lp(out, 3500) * np.exp(-t * 6) * np.minimum(1, t / 0.004) / len(chord) * 0.5


def pad(chord, d):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * nf(m) * k * t * (1 + det)) / k ** 1.5
            for m in chord for k in (1, 2, 3) for det in (-0.003, 0.003))
    env = np.minimum(1, t / 0.4) * np.minimum(1, (d - t) / 0.5).clip(0)
    return lp(s, 2500) * env / len(chord) * 0.4


MINOR = [[57, 60, 64], [53, 57, 60], [50, 53, 57], [52, 56, 59]]      # Am F Dm E  (problem)
MAJOR = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]      # C G Am F   (solution)


def beat_t(k):
    return GRID0 + k * BEAT


def kidx(t):
    return int(np.ceil((t - GRID0) / BEAT - 1e-6))


def music():
    out = np.zeros(N)
    K, S, C, HH, HO = kick(), snare(), clap(), hat(), hat(True)

    def section(t0, t1, prog, full=True, lead=True, gain=1.0):
        k0, k1 = kidx(t0), kidx(t1)
        for k in range(k0, k1):
            t = beat_t(k)
            b = k % 4
            bar = (k // 4) % 4
            ch = prog[bar]
            # drums
            if b == 0 or (full and b == 2 and k % 8 == 6):
                place(out, K, t, 0.9 * gain)
            if full and b in (1, 3):
                place(out, S, t, 0.55 * gain)
                place(out, C, t, 0.35 * gain)
            elif not full and b == 2:
                place(out, S, t, 0.45 * gain)
            if full and b == 3 and k % 8 == 7:
                place(out, K, t + BEAT * 0.5, 0.7 * gain)
            for h in range(2 if not full else 4):
                tt_ = t + h * BEAT / (2 if not full else 4)
                place(out, HH, tt_, (0.32 if h % 2 == 0 else 0.2) * gain)
            if full and b == 1:
                place(out, HO, t + BEAT * 0.5, 0.18 * gain)
            # 808 on the bar + syncopation
            if b == 0:
                place(out, bass808(ch[0] - 24, BEAT * 1.6), t, 0.55 * gain)
            if b == 2 and full:
                place(out, bass808(ch[0] - 24, BEAT * 0.9), t + BEAT * 0.5, 0.45 * gain)
            # chords
            if b == 0:
                place(out, pad(ch, BEAT * 4.1), t, 0.35 * gain)
            if full and b in (0, 2):
                place(out, stab([m + 12 for m in ch], 0.3), t + (BEAT * 0.5 if b == 2 else 0), 0.3 * gain)
            if lead:
                arp = [ch[0], ch[2], ch[1] + 12, ch[2]]
                for s in range(2):
                    m = arp[(b * 2 + s) % 4] + 12
                    place(out, pluck(m, 0.3, 0.8), t + s * BEAT / 2, 0.16 * gain)

    section(GRID0, 18.36, MINOR, full=False, lead=True, gain=0.8)   # problem: half-time groove
    section(20.24, 39.34, MAJOR, full=True)                          # drop
    # build 39.34-41.46: accelerating snare roll + rising pluck
    for k in range(kidx(39.34), kidx(41.46)):
        place(out, K, beat_t(k), 0.6)
    t = 39.34
    while t < 41.4:
        p = (t - 39.34) / 2.1
        place(out, S, t, 0.2 + 0.4 * p)
        t += BEAT / (2 if p < 0.4 else 4 if p < 0.75 else 8)
    section(41.46, 44.3, MAJOR, full=True)
    section(44.3, 52.04, MINOR, full=True, lead=False, gain=0.9)     # urgency
    section(52.04, 57.2, MAJOR, full=True)
    # ending: big chord ring
    for m in (48, 55, 60, 64, 67):
        place(out, pad([m], 3.2), 57.2, 0.5)
    place(out, stab([60, 64, 67, 72], 1.5), 57.2, 0.5)
    place(out, K, 57.2, 1.0)
    place(out, bass808(36, 2.5), 57.2, 0.6)
    for k in range(kidx(57.2), kidx(59.4)):
        place(out, HH, beat_t(k), 0.2)
        place(out, HH, beat_t(k) + BEAT / 2, 0.12)
    place(out, K, 59.35, 1.0)
    place(out, stab([60, 64, 67, 72, 76], 1.2), 59.35, 0.6)
    place(out, crash(), 59.35, 0.5)
    return out


# ------------------------------------------------------------------ sfx
def whoosh(d=0.35, seed=0):
    t = tt(d)
    shape = np.sin(np.pi * t / d) ** 2
    x = norm(bp(noise(d), 400, 6000)) * shape
    x = x * (0.5 + 0.5 * np.sin(np.pi * t / d))
    return x


def impact(d=1.3, big=1.0):
    t = tt(d)
    sub = np.sin(2 * np.pi * np.cumsum(36 + 90 * np.exp(-t * 10)) / SR) * np.exp(-t * 3)
    nz = lp(noise(d), 3000) * np.exp(-t * 22)
    return np.tanh(1.8 * (sub + 0.8 * norm(nz))) * 0.9 * big


def crash(d=2.2):
    t = tt(d)
    return hp(noise(d), 4000) * np.exp(-t * 2.2) * 0.6


def splash(d=0.35):
    t = tt(d)
    nz = bp(noise(d), 700, 5000) * np.exp(-t * 16)
    thud = np.sin(2 * np.pi * np.cumsum(60 + 120 * np.exp(-t * 30)) / SR) * np.exp(-t * 18)
    return norm(nz) * 0.6 + thud * 0.5


def popfx(f0=500, f1=1400, d=0.08):
    t = tt(d)
    return sweep(f0, f1, d) * np.exp(-t * 40)


def boing(d=0.7):
    t = tt(d)
    f = 180 + 120 * np.sin(2 * np.pi * 14 * t) * np.exp(-t * 3) + 140 * t
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4) * 0.8


def poof(d=0.7):
    t = tt(d)
    return lp(noise(d), 900) * np.exp(-t * 5) * np.minimum(1, t / 0.03) * 1.5


def bell(f, d=1.2):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 4)) * np.exp(-t * 4)


def shimmer():
    out = np.zeros(int(SR * 1.6))
    for i, m in enumerate([84, 88, 91, 96, 100]):
        place(out, bell(nf(m), 1.0), i * 0.05, 0.25)
    return out


def scratch():
    d = 0.5
    t = tt(d)
    f = np.where(t < 0.22, 300 + 1500 * (t / 0.22), 1800 - 1600 * ((t - 0.22) / 0.28))
    x = bp(noise(d), 300, 3000) * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(f) / SR / 8))
    tone = np.sin(2 * np.pi * np.cumsum(f * 0.25) / SR)
    return norm(x * 0.7 + tone * 0.4) * np.minimum(1, (d - t) / 0.05) * 0.8


def riser(d):
    t = tt(d)
    nz = norm(bp(noise(d), 500, 9000)) * (t / d) ** 2
    tone = sweep(150, 1200, d, 2) * (t / d) ** 2
    return nz * 0.6 + tone * 0.25


def kaching():
    out = np.zeros(int(SR * 1.6))
    place(out, bell(nf(96), 1.2), 0.0, 0.5)
    place(out, bell(nf(100), 1.2), 0.08, 0.5)
    place(out, hp(noise(0.12), 3000) * np.exp(-tt(0.12) * 40), 0, 0.5)
    return out


def clink():
    t = tt(0.3)
    return sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t * k) / i
               for i, (f, k) in enumerate([(2600, 16), (4100, 20), (5600, 26)], 1)) * 0.5


def tick(hi=True):
    t = tt(0.04)
    return (hp(noise(0.04), 2500) * 0.5 + np.sin(2 * np.pi * (2400 if hi else 1700) * t)) * np.exp(-t * 180)


def buzz(d):
    t = tt(d)
    s = np.sign(np.sin(2 * np.pi * 55 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t))
    return lp(s, 600) * np.minimum(1, t / 0.05) * np.minimum(1, (d - t) / 0.1).clip(0) * 0.5


def ding2():
    out = np.zeros(int(SR * 1.0))
    place(out, bell(nf(88), 0.7), 0, 0.6)
    place(out, bell(nf(93), 0.8), 0.13, 0.6)
    return out


def errbuzz():
    t = tt(0.16)
    s = np.sign(np.sin(2 * np.pi * 130 * t)) * 0.4
    out = np.zeros(int(SR * 0.4))
    place(out, s, 0)
    place(out, s, 0.2)
    return lp(out, 2000)


def bloop(f0=300, f1=900):
    t = tt(0.15)
    return sweep(f0, f1, 0.15) * np.exp(-t * 18)


def slide_up(d=0.6):
    t = tt(d)
    return sweep(400, 1600, d, 1.5) * np.minimum(1, t / 0.02) * np.minimum(1, (d - t) / 0.05).clip(0) * 0.5


def fall_whistle(d=0.45):
    t = tt(d)
    return sweep(1800, 500, d) * 0.35 * np.minimum(1, t / 0.02)


def success():
    out = np.zeros(int(SR * 1.0))
    for i, m in enumerate([76, 79, 84]):
        place(out, pluck(m + 12, 0.5, 1.0), i * 0.07, 0.6)
    return out


# event lists (seconds)
CUTS = [0.98, 2.96, 4.0, 5.6, 9.14, 10.98, 12.26, 14.14, 15.8, 16.98, 21.1, 22.06, 23.16, 24.08, 24.98, 25.9,
        26.58, 27.4, 28.9, 31.2, 33.0, 33.96, 36.42, 37.7, 39.34, 42.9, 44.3, 47.58, 50.32, 52.04, 55.82]
IMPACTS = [(0.0, 0.6), (1.54, 0.9), (13.22, 1.0), (17.14, 0.8), (20.24, 1.2), (30.46, 0.7), (35.46, 0.5),
           (38.42, 0.6), (41.46, 1.25), (44.52, 0.7), (57.94, 0.7)]
STAMPS = [17.6, 46.82, 51.12]
SPLASH = [0.0, 2.96, 10.98, 16.98, 21.1, 24.08, 26.58, 31.2, 37.7, 37.75, 37.85, 42.9, 44.3, 50.32, 55.82, 57.2,
          57.24, 57.3, 20.27, 20.3]
POPS = [0.18, 0.3, 0.98, 3.28, 4.0, 5.84, 6.74, 7.64, 8.24, 9.52, 14.14, 14.88, 15.9, 16.3, 18.78, 19.76, 28.58,
        29.78, 31.76, 33.2, 34.76, 36.84, 39.52, 40.3, 41.3, 42.44, 45.1, 45.52, 48.04, 48.84, 49.44, 52.04, 54.1,
        56.26, 56.84, 58.32] + [21.18, 22.14, 23.24, 24.16, 25.06, 25.98, 26.66, 27.48] \
    + [28.9 + 0.07 * i for i in range(8)] + [42.9 + 0.04 * i for i in range(8)] + [57.4 + 0.05 * i for i in range(8)]
SHIMMER = [24.2, 25.95, 32.24, 38.42, 57.94]


def sfx():
    out = np.zeros(N)
    for i, t in enumerate(CUTS):
        place(out, whoosh(0.3), t - 0.12, 0.35)
    for t, g in IMPACTS:
        place(out, impact(big=g), t, 0.55 * g)
    place(out, crash(), 20.24, 0.45)
    place(out, crash(), 41.46, 0.45)
    for t in STAMPS:
        place(out, impact(0.5, 0.7), t, 0.45)
        place(out, popfx(200, 90, 0.1), t, 0.5)
    for t in SPLASH:
        place(out, splash(), t, 0.4)
    for i, t in enumerate(POPS):
        f0 = 420 + (i * 97) % 400
        place(out, popfx(f0, f0 * 2.4), t, 0.22)
    for t in SHIMMER:
        place(out, shimmer(), t, 0.5)
    place(out, boing(), 3.3, 0.35)
    place(out, poof(), 4.64, 0.6)
    place(out, errbuzz(), 11.5, 0.3)
    place(out, fall_whistle(), 12.78, 0.4)
    place(out, slide_up(0.5), 15.8, 0.35)
    place(out, slide_up(0.4), 48.84, 0.35)
    place(out, scratch(), 18.3, 0.55)
    place(out, riser(1.85), 18.4, 0.45)
    place(out, riser(2.1), 39.36, 0.4)
    place(out, kaching(), 41.46, 0.7)
    for k in range(14):
        place(out, clink(), 41.55 + k * 0.06 + rng.uniform(0, 0.03), 0.22)
    for k, t in enumerate(np.arange(47.6, 48.84, 0.15)):
        place(out, tick(k % 2 == 0), t, 0.35)
    place(out, buzz(0.95), 35.46, 0.3)
    place(out, ding2(), 53.1, 0.45)
    place(out, success(), 32.4, 0.3)
    place(out, success(), 55.87, 0.4)
    for k in range(3):
        place(out, bloop(300 + 120 * k, 900 + 200 * k), 21.25 + k * 0.07, 0.25)
        place(out, bloop(500, 1300), 25.1 + k * 0.2, 0.18)
    place(out, whoosh(0.6), 22.1, 0.35)
    place(out, slide_up(0.5) * 0.6, 50.5, 0.3)
    return out


# ------------------------------------------------------------------ mix
def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "assets", "voiceover.mp3"),
                          "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[: min(N, len(v))] = v[:N]
    return out


def envelope(x, win=0.05):
    n = int(SR * win)
    e = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, "same"))
    e = e / (np.percentile(e[e > 1e-4], 90) + 1e-9)
    # fast attack, slow release
    b, a = signal.butter(1, 4 / (SR / 2))
    return np.clip(signal.filtfilt(b, a, np.clip(e * 3, 0, 1)), 0, 1)


def write(path, x):
    x = np.clip(x, -1, 1)
    st = (np.stack([x, x], 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(st.tobytes())


def main():
    os.makedirs(BUILD, exist_ok=True)
    voice = load_voice()
    voice = voice / (np.abs(voice).max() + 1e-9) * 0.9
    duck = envelope(voice)
    mus = music()
    mus = mus / (np.abs(mus).max() + 1e-9)
    mus = lp(mus, 9000) * (0.6 - 0.35 * duck)         # music sits ~11 dB under speech, louder in gaps
    fx = sfx()
    fx = fx / (np.abs(fx).max() + 1e-9) * (0.75 - 0.25 * duck)
    fade = np.minimum(1, (DUR - np.arange(N) / SR) / 0.6).clip(0)
    mix = (voice + mus + fx) * fade
    nom = (voice + fx) * fade
    pk = max(np.abs(mix).max(), np.abs(nom).max())
    write(os.path.join(BUILD, "_mix.wav"), np.tanh(mix / pk * 1.1) * 0.95)
    write(os.path.join(BUILD, "_nomusic.wav"), np.tanh(nom / pk * 1.1) * 0.95)
    print("audio -> build/_mix.wav, build/_nomusic.wav")


if __name__ == "__main__":
    main()
