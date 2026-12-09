#!/usr/bin/env python3
"""Sound for the promo: an upbeat synthesised music bed + sound effects on the same moments the
animation hits (events.py), ducked under the voiceover. Everything is generated here from code,
so there is no third-party audio in the video.

    python3 promo/src/sound.py   -> promo/output/_mix.wav   (voice + music + sfx)
                                 -> promo/output/_voice.wav (voice only, padded)
"""
import os
import subprocess

import numpy as np
from scipy import signal

from events import (ALARM, BIG, BUZZ, CHIME, COIN, DRIPS, DUR, HIT, PARADE, POP, RISERS, SCENE_T,
                    SCRATCH)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SR = 44100
N = int(SR * DUR)
rng = np.random.default_rng(1)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(round(t0 * SR))
    if i < 0:
        sig = sig[-i:]
        i = 0
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def filt(x, kind, f, order=2):
    sos = signal.butter(order, f, kind, fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


def nf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def saw(f, t, n=12):
    return sum(np.sin(2 * np.pi * k * f * t) / k for k in range(1, n + 1)) * 0.55


# ================================================================== drums / instruments
def kick(d=0.42):
    t = tt(d)
    f = 45 + 110 * np.exp(-t * 28)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    click = filt(rng.standard_normal(len(t)), "highpass", 2500) * np.exp(-t * 300) * 0.25
    return np.tanh(1.8 * (x + click))


def clap(d=0.25):
    t = tt(d)
    nz = filt(rng.standard_normal(len(t)), "bandpass", [900, 3500])
    env = np.exp(-t * 22)
    for k in (0.0, 0.011, 0.022):
        env += np.exp(-np.maximum(0, t - k) * 120) * (t >= k) * 0.6
    return norm(nz * env)


def hat(d=0.05, open_=False):
    d = 0.22 if open_ else d
    t = tt(d)
    nz = filt(rng.standard_normal(len(t)), "highpass", 7000)
    return norm(nz * np.exp(-t * (14 if open_ else 90)))


def bass(m, d=0.42):
    t = tt(d)
    f = nf(m)
    x = saw(f, t, 8)
    x = filt(x, "lowpass", 900)
    return x * np.minimum(1, t / 0.005) * np.exp(-t * 4.5)


def stab(ms, d=0.35):
    t = tt(d)
    x = sum(saw(nf(m) * (1 + det), t, 10) for m in ms for det in (-0.006, 0.0, 0.006))
    x = filt(x, "lowpass", 3200)
    return norm(x) * np.minimum(1, t / 0.004) * np.exp(-t * 9)


def pad(ms, d):
    t = tt(d)
    x = sum(saw(nf(m) * (1 + det), t, 6) for m in ms for det in (-0.004, 0.004))
    x = filt(x, "lowpass", 1800)
    env = np.minimum(1, t / 0.4) * np.clip((d - t) / 0.5, 0, 1)
    return norm(x) * env


def pluck(m, d=0.5):
    t = tt(d)
    f = nf(m)
    x = sum(np.sin(2 * np.pi * k * f * t) * np.exp(-t * (5 + 3 * k)) / k ** 1.3 for k in range(1, 7))
    return x * np.minimum(1, t / 0.003)


def bell(m, d=1.4):
    t = tt(d)
    f = nf(m)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 4)) * np.exp(-t * 3)


# chord progressions (midi notes)
POP_PROG = [[48, 52, 55], [55, 59, 62], [57, 60, 64], [53, 57, 60]]      # C G Am F
MINOR_PROG = [[57, 60, 64], [53, 57, 60], [50, 53, 57], [52, 56, 59]]    # Am F Dm E
DREAM_PROG = [[53, 57, 60, 64], [55, 59, 62, 65], [52, 55, 59, 62], [57, 60, 64, 67]]  # Fmaj7 G7 Em7 Am7
BEAT = 0.5  # 120 bpm


def groove(out, t0, t1, prog, energy=1.0, drums=True, hats=True, stabs=True, lead=True, grid0=None):
    """Four-on-the-floor pop/house groove from t0 to t1 (bars of 4 beats)."""
    g0 = t0 if grid0 is None else grid0
    bar = 4 * BEAT
    k = int(np.floor((t0 - g0) / bar))
    while g0 + k * bar < t1:
        st = g0 + k * bar
        ch = prog[k % len(prog)]
        for b in range(4):
            bt = st + b * BEAT
            if not (t0 - 1e-6 <= bt < t1):
                continue
            if drums:
                place(out["drums"], kick(), bt, 0.9 * energy)
                if b in (1, 3):
                    place(out["drums"], clap(), bt, 0.45 * energy)
            if hats:
                place(out["drums"], hat(open_=True), bt + BEAT / 2, 0.16 * energy)
                for s in (0.25, 0.75):
                    place(out["drums"], hat(), bt + s * BEAT, 0.09 * energy)
            # bass on the off-beats
            place(out["bass"], bass(ch[0] - 12, 0.24), bt + BEAT / 2, 0.55 * energy)
            place(out["bass"], bass(ch[0] - 24, 0.2), bt, 0.35 * energy)
            if stabs and b in (0, 2):
                place(out["keys"], stab([m + 12 for m in ch], 0.3), bt + (0.75 * BEAT if b == 2 else 0), 0.2 * energy)
        if lead:
            arp = [ch[0], ch[1], ch[2], ch[0] + 12, ch[2], ch[1], ch[2], ch[0] + 12]
            for i, m in enumerate(arp):
                at = st + i * BEAT / 2
                if t0 <= at < t1:
                    place(out["keys"], pluck(m + 24, 0.35), at, 0.09 * energy)
        place(out["pads"], pad([m + 12 for m in ch], bar + 0.4), st, 0.08 * energy)
        k += 1


def music():
    out = {k: np.zeros(N) for k in ("drums", "bass", "keys", "pads")}
    # 0 - 14.1: problems — sneaky minor groove, lighter drums
    g = 0.0
    k = 0
    while g + k * 2.0 < SCRATCH:
        st = g + k * 2.0
        ch = MINOR_PROG[k % 4]
        for b in range(4):
            bt = st + b * BEAT
            if bt >= SCRATCH:
                break
            place(out["drums"], kick(0.3), bt, 0.55 if b in (0, 2) else 0.0)
            if b in (1, 3):
                place(out["drums"], clap(0.15), bt, 0.18)
            place(out["drums"], hat(), bt + BEAT / 2, 0.07)
            place(out["bass"], bass(ch[0] - 24, 0.3), bt, 0.4)
            place(out["keys"], pluck(ch[(b * 2) % 3] + 12, 0.25), bt + BEAT / 2, 0.12)
        place(out["pads"], pad(ch, 2.3), st, 0.05)
        k += 1
    for v in out.values():  # tape-stop on "Eh!"
        i = int(SCRATCH * SR)
        v[i:] = 0
    # 15.0 - 18.54: build-up to "Jom Trade-In"
    for i, m in enumerate([60, 64, 67, 72, 64, 67, 72, 76, 67, 72, 76, 79, 72, 76, 79, 84]):
        place(out["keys"], pluck(m, 0.4), 15.9 + i * 0.165, 0.13)
    place(out["pads"], pad([48, 55, 60, 64], 3.0), 15.6, 0.1)
    for i in range(16):  # snare roll
        place(out["drums"], clap(0.12), 17.54 + i * 0.0625, 0.12 + 0.3 * i / 16)
    # 18.54 - 45.9: main groove, downbeat on "Coway, Jom Trade-In!"
    groove(out, 18.54, 45.9, POP_PROG, 1.0, grid0=18.54)
    # 45.9 - 56.7: dreamy "Bayangkan" — pads + bells, no drums
    k = 0
    while 45.9 + k * 2.0 < 56.7:
        st = 45.9 + k * 2.0
        ch = DREAM_PROG[k % 4]
        place(out["pads"], pad([m + 12 for m in ch], 2.5), st, 0.1)
        place(out["bass"], bass(ch[0] - 12, 1.6), st, 0.3)
        for i, m in enumerate([ch[0], ch[2], ch[3], ch[1] + 12, ch[2] + 12, ch[3]]):
            place(out["keys"], bell(m + 24, 1.0), st + i * 0.333, 0.06)
        if st >= 50.0:
            place(out["drums"], kick(0.3), st, 0.35)
            place(out["drums"], kick(0.3), st + 1.0, 0.3)
        k += 1
    # 56.7 - 64.14: chill spa — half-time drums, warm keys
    k = 0
    while 56.7 + k * 2.0 < 64.14:
        st = 56.7 + k * 2.0
        ch = DREAM_PROG[(k + 2) % 4]
        place(out["pads"], pad([m + 12 for m in ch], 2.5), st, 0.11)
        place(out["bass"], bass(ch[0] - 12, 1.2), st, 0.32)
        if st >= 58.1:
            place(out["drums"], kick(0.35), st, 0.5)
            place(out["drums"], clap(0.2), st + 1.0, 0.18)
            for b in range(4):
                place(out["drums"], hat(), st + b * BEAT + 0.25, 0.05)
        for i, m in enumerate([ch[0], ch[1], ch[2], ch[3]]):
            place(out["keys"], pluck(m + 12, 0.9), st + i * 0.5 + 0.25, 0.08)
        k += 1
    # 64.14 - 70.28: back to the groove
    groove(out, 64.14, 70.28, POP_PROG, 1.0, grid0=64.14)
    # 70.28 - 73.68: urgent — driving eighths
    for i in range(int((73.68 - 70.28) / 0.25)):
        bt = 70.28 + i * 0.25
        place(out["drums"], kick(0.2), bt, 0.4 if i % 2 == 0 else 0.15)
        place(out["bass"], bass(45 - 12 + (i // 8) % 2, 0.2), bt, 0.45)
    # 73.68 - end: full groove, final chord on "Eppy Coway"
    groove(out, 74.88, 82.88, POP_PROG, 0.85, grid0=74.88)
    groove(out, 73.68, 74.88, POP_PROG, 0.6, drums=False, hats=True, stabs=False, grid0=74.88)
    for m in (48, 55, 60, 64, 67, 72):
        place(out["pads"], pad([m], 2.6), 82.88, 0.12)
        place(out["keys"], pluck(m + 12, 2.0), 82.88, 0.12)
    place(out["drums"], kick(0.6), 82.88, 1.0)
    mixd = out["drums"] * 1.0 + out["bass"] * 0.9 + out["keys"] * 1.0 + out["pads"] * 1.0
    return filt(mixd, "lowpass", 12000)


# ================================================================== sfx
def whoosh(d=0.5):
    t = tt(d)
    shape = np.sin(np.pi * t / d) ** 2
    nz = rng.standard_normal(len(t))
    lo = filt(nz, "bandpass", [300, 1200])
    hi = filt(nz, "bandpass", [1500, 6000])
    x = lo * (1 - t / d) + hi * (t / d)
    return norm(x * shape)


def boom(d=1.3):
    t = tt(d)
    f = 38 + 70 * np.exp(-t * 10)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3)
    nz = filt(rng.standard_normal(len(t)), "lowpass", 3000) * np.exp(-t * 20)
    return np.tanh(2 * (sub + 0.7 * norm(nz)))


def thwack(d=0.3):
    t = tt(d)
    f = 70 + 160 * np.exp(-t * 35)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14)
    nz = filt(rng.standard_normal(len(t)), "bandpass", [800, 5000]) * np.exp(-t * 45)
    return np.tanh(1.5 * (x + 0.8 * norm(nz)))


def popfx(f0=420, f1=1150, d=0.09):
    t = tt(d)
    f = f0 + (f1 - f0) * (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45)


def chaching():
    out = np.zeros(int(SR * 1.2))
    t = tt(0.05)
    place(out, filt(rng.standard_normal(len(t)), "highpass", 3000) * np.exp(-t * 80), 0.0, 0.6)  # "cha"
    t = tt(1.0)
    ring = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t * k) / i
               for i, (f, k) in enumerate([(2093, 5), (2637, 6), (3136, 7), (4186, 9), (5274, 12)], 1))
    place(out, ring, 0.07, 0.6)
    return out


def scratch(d=0.55):
    t = tt(d)
    rate = 1 + 0.9 * np.sin(2 * np.pi * 5.5 * t)
    nz = rng.standard_normal(len(t))
    x = np.zeros(len(t))
    # band-passed noise whose centre swings with the "record" speed
    for a, b in [(0, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.0)]:
        i0, i1 = int(a * len(t)), int(b * len(t))
        fc = 600 + 1400 * rate[(i0 + i1) // 2]
        x[i0:i1] = filt(nz[i0:i1], "bandpass", [fc * 0.5, fc * 1.6])
    tone = np.sin(2 * np.pi * np.cumsum(300 * rate) / SR)
    return norm(x + 0.4 * tone) * np.minimum(1, t / 0.01) * np.clip((d - t) / 0.1, 0, 1)


def buzz(d):
    t = tt(d)
    x = signal.sawtooth(2 * np.pi * 58 * t) + 0.5 * signal.square(2 * np.pi * 117 * t)
    rattle = 0.6 + 0.4 * (np.sin(2 * np.pi * 13 * t) > 0.3)
    x = filt(x * rattle, "lowpass", 1400)
    return norm(x) * np.minimum(1, t / 0.05) * np.clip((d - t) / 0.2, 0, 1)


def blip():
    t = tt(0.16)
    f = 500 + 1300 * (t / 0.16) ** 0.6
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22)


def shimmer(root=84):
    out = np.zeros(int(SR * 2.0))
    for i, m in enumerate([0, 4, 7, 12, 16, 19]):
        place(out, bell(root + m, 1.4), i * 0.06, 0.3)
    return out


def riser(d):
    t = tt(d)
    nz = rng.standard_normal(len(t))
    segs = 24
    x = np.zeros(len(t))
    for s in range(segs):
        i0, i1 = s * len(t) // segs, (s + 1) * len(t) // segs
        fc = 400 + 7000 * (s / segs) ** 2
        x[i0:i1] = filt(nz[i0:i1], "bandpass", [fc * 0.7, min(fc * 1.4, 20000)])
    tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / d) ** 2) / SR)
    return (0.7 * norm(x) + 0.3 * tone) * (t / d) ** 2


def siren(d):
    t = tt(d)
    f = np.where((t * 2.5) % 1 < 0.5, 880, 660)
    x = signal.square(2 * np.pi * np.cumsum(f) / SR) * 0.5 + np.sin(2 * np.pi * np.cumsum(f) / SR)
    return filt(x, "lowpass", 2500) * np.minimum(1, t / 0.05) * np.clip((d - t) / 0.3, 0, 1)


def tick():
    t = tt(0.03)
    return rng.standard_normal(len(t)) * np.exp(-t * 300) * 0.5 + np.sin(2 * np.pi * 2600 * t) * np.exp(-t * 200)


def sfx():
    out = np.zeros(N)
    for t0 in SCENE_T[1:]:
        place(out, whoosh(0.45), t0 - 0.22, 0.45)
    for t0 in BIG:
        place(out, boom(), t0, 0.6)
    for t0 in HIT:
        place(out, thwack(), t0, 0.4)
    for i, t0 in enumerate(POP + [26.96 + i * 0.07 for i in range(7)]):
        place(out, popfx(400 + 45 * (i % 5), 1000 + 70 * (i % 4)), t0, 0.32)
    for t0 in COIN:
        place(out, chaching(), t0 + 0.03, 0.5)
    place(out, scratch(), SCRATCH - 0.05, 0.75)
    for t0, d in BUZZ:
        place(out, buzz(d), t0, 0.28)
    for t0 in DRIPS:
        place(out, blip(), t0, 0.3)
    for t0 in CHIME:
        place(out, shimmer(), t0, 0.45)
    for t0, d in RISERS:
        place(out, riser(d), t0, 0.4)
    place(out, siren(ALARM[1]), ALARM[0], 0.07)
    for i in range(28):  # price counter ticking up
        place(out, tick(), 10.2 + i * 0.06, 0.25)
    for t0 in [p[0] for p in PARADE]:
        place(out, popfx(300, 700, 0.12), t0 + 0.3, 0.25)  # product lands
    return out


# ================================================================== mix
def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(ROOT, "assets", "voiceover.mp3"),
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
    env = np.pad(np.repeat(envb, hop), (0, N - len(blocks) * hop))
    duck = 1 - 0.7 * np.clip(env / 0.25, 0, 1)
    m = music()
    m *= 0.15 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = sfx()
    s *= 0.3 / (np.percentile(np.abs(s), 99.95) + 1e-9)
    mixd = voice + m * duck + s * (1 - 0.35 * np.clip(env / 0.25, 0, 1))
    f = np.ones(N)
    f[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd *= f
    mixd = np.tanh(mixd * 1.1) / np.tanh(1.1)
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(ROOT, "output")
    os.makedirs(out, exist_ok=True)
    write_wav(os.path.join(out, "_mix.wav"), mixd)
    write_wav(os.path.join(out, "_voice.wav"), voice * f)
    print("audio ->", out)


if __name__ == "__main__":
    main()
