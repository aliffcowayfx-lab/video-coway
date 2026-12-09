#!/usr/bin/env python3
"""Sound design: an upbeat synthesised beat + SFX on every slam, ducked under the voice.

    python3 video/sound.py   -> output/_mix.wav   (voice + beat + sfx)
                             -> output/_voice.wav (voice only)
Everything is generated from code (no third-party audio), so it is safe to post.
"""
import os
import subprocess
import sys

import numpy as np
from scipy.signal import butter, lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
SR = 44100
DUR = 60.0
N = int(SR * DUR)
rng = np.random.default_rng(3)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    if i >= len(buf) or i < 0:
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def lp(x, f):
    b, a = butter(2, f / (SR / 2), "low")
    return lfilter(b, a, x)


def hp(x, f):
    b, a = butter(2, f / (SR / 2), "high")
    return lfilter(b, a, x)


def bp(x, f0, f1):
    b, a = butter(2, [f0 / (SR / 2), f1 / (SR / 2)], "band")
    return lfilter(b, a, x)


def nfreq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


# ------------------------------------------------------------------ drums
def kick():
    t = tt(0.45)
    f = 45 + 110 * np.exp(-t * 28)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)
    click = hp(rng.standard_normal(len(t)), 2000) * np.exp(-t * 300) * 0.3
    return np.tanh(2.2 * (body + click))


def snare():
    t = tt(0.3)
    nz = bp(rng.standard_normal(len(t)), 1200, 9000) * np.exp(-t * 18)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)
    return norm(0.8 * norm(nz) + 0.5 * tone)


def clap():
    out = np.zeros(int(SR * 0.3))
    for i, d in enumerate((0, 0.011, 0.023)):
        t = tt(0.25)
        place(out, bp(rng.standard_normal(len(t)), 900, 5000) * np.exp(-t * (60 if i < 2 else 16)), d)
    return norm(out)


def hat(open_=False):
    t = tt(0.25 if open_ else 0.05)
    return norm(hp(rng.standard_normal(len(t)), 7000)) * np.exp(-t * (14 if open_ else 90))


def bass808(f, d):
    t = tt(d)
    ff = f * (1 + 0.6 * np.exp(-t * 40))
    s = np.sin(2 * np.pi * np.cumsum(ff) / SR)
    env = np.minimum(1, t / 0.005) * np.exp(-t * 1.6) * np.minimum(1, (d - t) / 0.03).clip(0)
    return np.tanh(1.8 * s) * env


def pluck(f, d=0.5):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * t) / k ** 1.2 for k in range(1, 8))
    return s * np.exp(-t * 7) * np.minimum(1, t / 0.003)


def stab(m_list, d=0.35):
    t = tt(d)
    s = sum(sum(np.sin(2 * np.pi * nfreq(m) * (1 + det) * t) for det in (-0.006, 0, 0.006)) for m in m_list)
    s = np.sign(s) * np.abs(s) ** 0.8
    return lp(s, 3500) * np.exp(-t * 9) * np.minimum(1, t / 0.004)


def pad(m_list, d):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * nfreq(m) * (1 + det) * t + k) / 1.0
            for k, m in enumerate(m_list) for det in (-0.004, 0.004))
    return s * np.minimum(1, t / 0.3) * np.minimum(1, (d - t) / 0.4).clip(0)


# ------------------------------------------------------------------ SFX
def whoosh(d=0.4):
    t = tt(d)
    nz = rng.standard_normal(len(t))
    out = np.zeros_like(nz)
    for k, f in enumerate(np.linspace(400, 5000, 8)):
        seg = bp(nz, f * 0.7, min(f * 1.4, 18000))
        out += seg * np.exp(-((t / d - k / 8) ** 2) / 0.02)
    return norm(out) * np.sin(np.pi * t / d) ** 2


def impact():
    t = tt(0.9)
    f = 40 + 60 * np.exp(-t * 10)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4)
    nz = lp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 25)
    return np.tanh(1.8 * (sub + 0.8 * norm(nz)))


def pop(f0=500, f1=1300, d=0.08):
    t = tt(d)
    f = f0 + (f1 - f0) * t / d
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 40)


def ding(f=1568, d=1.2):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-t * 6)
            + 0.3 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t * 9)) * np.exp(-t * 4)


def kaching():
    out = np.zeros(int(SR * 1.4))
    t = tt(0.06)
    place(out, hp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 60), 0, 0.6)
    place(out, ding(2093), 0.05, 0.6)
    place(out, ding(2637), 0.12, 0.5)
    return out


def alarm(d=0.5):
    t = tt(d)
    f = np.where((t * 8).astype(int) % 2 == 0, 880, 660)
    return np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.4 * np.minimum(1, (d - t) / 0.05).clip(0)


def tick():
    t = tt(0.03)
    return hp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 300) + np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 200)


def riser(d):
    t = tt(d)
    nz = rng.standard_normal(len(t))
    hi = hp(nz, 1500) * (t / d) ** 2
    tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / d) ** 2) / SR) * (t / d) ** 2
    return 0.6 * norm(hi) + 0.3 * tone


def scratch(d=0.25):
    t = tt(d)
    f = 300 + 1500 * np.abs(np.sin(2 * np.pi * t / d * 1.5))
    return bp(rng.standard_normal(len(t)), 500, 4000) * 0.5 + np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 * np.exp(-t * 6)


def rewind(d=0.8):
    t = tt(d)
    f = 1800 - 1500 * t / d
    return np.sign(np.sin(2 * np.pi * np.cumsum(f * (1 + 0.3 * np.sin(2 * np.pi * 18 * t))) / SR)) * 0.3 * \
        np.minimum(1, (d - t) / 0.1).clip(0)


# ------------------------------------------------------------------ beat
PROG = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]   # Am F C G
BEAT = 60 / 112


def section(out, t0, t1, anchor, kind):
    b = BEAT
    k = 0
    while anchor + k * b < t1:
        st = anchor + k * b
        if st < t0 - 1e-6:
            k += 1
            continue
        bar, beat = divmod(k, 4)
        ch = PROG[bar % 4]
        if kind in ("full", "verse", "chill"):
            if beat in (0, 2) or (kind == "full" and beat == 3 and bar % 2 == 1):
                place(out["drums"], kick(), st, 1.0 if kind != "chill" else 0.7)
            if kind == "full" and beat == 2 and bar % 2 == 0:
                place(out["drums"], kick(), st + b * 0.75, 0.7)
            if beat in (1, 3) and kind != "chill":
                place(out["drums"], snare(), st, 0.55)
                place(out["drums"], clap(), st, 0.45)
            if beat in (1, 3) and kind == "chill":
                place(out["drums"], clap(), st, 0.35)
            for s in range(2 if kind != "full" else 4):
                place(out["drums"], hat(s == 2 and kind == "full" and beat == 3), st + s * b / (2 if kind != "full" else 4),
                      0.22 if s % 2 == 0 else 0.13)
            if beat == 0:
                place(out["bass"], bass808(nfreq(ch[0] - 24), b * 2.6), st, 0.9)
            if beat == 2 and kind == "full":
                place(out["bass"], bass808(nfreq(ch[0] - 24), b * 1.6), st + b * 0.5, 0.7)
            if kind == "full":
                if beat in (0, 2) or beat == 3:
                    place(out["synth"], stab([m + 12 for m in ch], 0.3), st + (b * 0.5 if beat == 3 else 0), 0.5)
                for s in range(4):
                    m = ch[(beat + s) % 3] + 24
                    place(out["synth"], pluck(nfreq(m), 0.3), st + s * b / 4, 0.12)
            elif kind == "verse":
                if beat == 0:
                    place(out["synth"], pad([m for m in ch], b * 4.2), st, 0.12)
                place(out["synth"], pluck(nfreq(ch[beat % 3] + 12), 0.5), st, 0.22)
            else:
                if beat == 0:
                    place(out["synth"], pad([m + 12 for m in ch], b * 4.2), st, 0.14)
                for s in range(2):
                    place(out["synth"], pluck(nfreq(ch[(beat * 2 + s) % 3] + 24), 0.6), st + s * b / 2, 0.14)
        k += 1


def music():
    out = {k: np.zeros(N) for k in ("drums", "bass", "synth")}
    section(out, 0.0, 9.1, 0.0, "verse")
    section(out, 9.1, 18.18, 9.1, "verse")
    # break: "tapi satu hari, saya jumpa" -> riser into the drop on "Coway"
    place(out["synth"], pad([57, 60, 64, 69], 2.3), 18.18, 0.16)
    place(out["synth"], riser(2.15), 18.2, 0.5)
    section(out, 20.36, 31.2, 20.36, "full")
    section(out, 31.2, 39.16, 31.2, "chill")
    # build: snare roll into "RM20"
    for i in range(28):
        tt0 = 39.16 + (41.58 - 39.16) * (1 - (1 - i / 28) ** 1.6)
        place(out["drums"], snare(), tt0, 0.2 + 0.35 * i / 28)
    place(out["synth"], riser(2.4), 39.18, 0.45)
    section(out, 41.58, 57.46, 41.58, "full")
    for m in (45, 57, 60, 64, 69):
        place(out["synth"], pad([m], 2.5), 57.46, 0.12)
    place(out["bass"], bass808(nfreq(33), 2.4), 57.46, 0.9)
    place(out["drums"], kick(), 57.46, 1.0)
    return out


# ------------------------------------------------------------------ events (match render.py)
def sfx():
    import render as R  # noqa: E402  (timings live in render.py)
    out = np.zeros(N)
    w = whoosh()
    for p in R.PARADE:
        place(out, w, p[2] - 0.2, 0.5)
        place(out, impact(), p[2] + 0.14, 0.35)
    for t0, _ in R.WIPES:
        place(out, whoosh(0.5), t0 - 0.25, 0.55)
    for t0, amp in R.IMPACTS:
        place(out, impact(), t0, 0.25 + amp / 60)
    pops = [0.02, 0.34, 3.25, 3.32, 3.39, 5.6, 5.68, 5.76, 5.95, 6.07, 6.19, 7.1, 7.72, 8.36, 9.62, 11.16,
            12.32, 14.04, 16.06, 18.18, 18.9, 19.98, 29.06, 30.12, 31.2, 31.78, 33.06, 34.12, 34.9, 35.5, 36.34,
            37.86, 38.52, 39.58, 40.64, 41.3, 42.9, 44.56, 45.32, 46.32, 47.58, 49.04, 49.5, 52.0, 52.38,
            53.6, 54.9, 55.3, 56.9, 57.46, 59.0] + [29.0 + j * 0.06 for j in range(9)] + \
        [50.4 + j * 0.03 for j in range(10)] + [p[2] + 0.05 for p in R.PARADE]
    for i, t in enumerate(pops):
        place(out, pop(420 + 50 * (i % 6), 1100 + 80 * (i % 5)), t, 0.3)
    place(out, rewind(), 9.2, 0.35)
    for t in (41.58,):
        place(out, kaching(), t, 0.7)
    place(out, ding(1319), 20.36, 0.35)
    place(out, ding(1760), 30.68, 0.35)
    place(out, ding(2093), 32.3, 0.3)
    place(out, ding(1568), 56.38, 0.35)
    place(out, alarm(0.9), 44.56, 0.25)
    place(out, alarm(0.6), 51.2, 0.22)
    for i in range(10):
        place(out, tick(), 52.0 + i * 0.13, 0.35)
    for i in range(9):
        place(out, tick(), 50.45 + i * 0.094, 0.3)
    for t in (11.4, 11.7, 12.0):
        place(out, pop(900, 300, 0.1), t, 0.3)
    place(out, scratch(), 47.55, 0.4)
    place(out, scratch(), 48.1, 0.3)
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
    a = np.abs(voice)
    hop = 441
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb, v = np.zeros_like(blocks), 0.0
    for i, b in enumerate(blocks):
        v = b if b > v else v * 0.92
        envb[i] = v
    env = np.pad(np.repeat(envb, hop), (0, N - len(blocks) * hop))
    vo = np.clip(env / 0.2, 0, 1)
    m = music()
    drums = m["drums"] * 0.75
    bass = lp(m["bass"], 400)
    synth = lp(m["synth"], 7000)
    # keep the beat out of the voice's way: duck synth/bass hard, drums a bit
    beat = drums * (1 - 0.35 * vo) + bass * 0.55 * (1 - 0.3 * vo) + synth * 0.6 * (1 - 0.6 * vo)
    beat = hp(beat, 30)
    beat *= 0.11 / (np.percentile(np.abs(beat), 99.5) + 1e-9)
    s = sfx()
    s *= 0.2 / (np.percentile(np.abs(s), 99.9) + 1e-9)
    mixd = voice + beat + s * (1 - 0.35 * vo)
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd *= fade
    mixd = np.tanh(mixd * 1.1) / np.tanh(1.1)
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(REPO, "output")
    os.makedirs(out, exist_ok=True)
    write_wav(os.path.join(out, "_mix.wav"), mixd)
    write_wav(os.path.join(out, "_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_mix.wav, output/_voice.wav")


if __name__ == "__main__":
    main()
