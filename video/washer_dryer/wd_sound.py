#!/usr/bin/env python3
"""Sound design for the washer-dryer video: synthesised SFX, rain and a soft music bed, ducked under
a compressed, louder voiceover. Building blocks are shared with video/sound.py.

    python3 video/washer_dryer/wd_sound.py   -> output/_wd_mix.wav    (voice + music + sfx)
                                             -> output/_wd_voice.wav  (voice only)
Everything is generated from scratch (no third-party audio), so it is safe to post.
"""
import os
import subprocess
import sys

import numpy as np
from scipy.signal import butter, lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import sound as S  # noqa: E402
from sound import SR, bell, clink, heartbeat, impact, nfreq, pad_note, place, pluck, riser, shimmer, thump, tick, tt, whoosh  # noqa: E402,F401

REPO = S.REPO
VOICE = os.path.join(REPO, "assets", "washer-dryer", "voiceover.mp3")
DUR = 80.0
N = int(SR * DUR)
rng = np.random.default_rng(3)
S.N = N


def band(x, lo=None, hi=None):
    if lo and hi:
        b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], "band")
    elif lo:
        b, a = butter(2, lo / (SR / 2), "high")
    else:
        b, a = butter(2, hi / (SR / 2), "low")
    return lfilter(b, a, x)


def env_curve(points):
    """Piecewise-linear gain curve over the whole timeline: [(t, gain), ...]."""
    ts = np.arange(N) / SR
    return np.interp(ts, [p[0] for p in points], [p[1] for p in points])


# ------------------------------------------------------------------ extra SFX
def ping():
    out = np.zeros(int(SR * 0.6))
    place(out, bell(nfreq(88), 0.5), 0, 0.5)
    place(out, bell(nfreq(93), 0.5), 0.09, 0.5)
    return out


def ding():
    out = bell(nfreq(91), 1.4) * 0.8
    place(out, bell(nfreq(98), 1.0), 0, 0.3)
    return out


def alarm(d=1.1):
    out = np.zeros(int(SR * d))
    for i in range(int(d / 0.07)):
        place(out, bell(nfreq(96 if i % 2 else 100), 0.12), i * 0.07, 0.35)
    return out


def thunder():
    t = tt(2.6)
    x = band(rng.standard_normal(len(t)), hi=320) * (np.exp(-t * 1.6) * (1 + 0.6 * np.sin(t * 9)))
    x = x / (np.abs(x).max() + 1e-9)
    out = 0.6 * x
    place(out, impact(1.4), 0, 0.5)
    return out


def hiss(d):
    t = tt(d)
    x = band(rng.standard_normal(len(t)), lo=3000)
    shape = np.sin(np.pi * t / d) ** 0.5
    return x / (np.abs(x).max() + 1e-9) * shape


# ------------------------------------------------------------------ music
SAD = S.SAD
LIFT = S.LIFT


def section(out, t0, t1, chords, bar=2.4, arp=True, kick=False, sixteenths=False, pad_gain=0.1, oct=-12):
    k = 0
    while t0 + k * bar < t1:
        st = t0 + k * bar
        ch = chords[k % 4]
        d = min(bar + 0.6, t1 - st + 0.6)
        for m in ch:
            place(out, pad_note(nfreq(m + oct), d), st, pad_gain)
        if arp:
            seq = [ch[0], ch[1], ch[2], ch[0] + 12, ch[2], ch[1], ch[0] + 12, ch[2]]
            for i, m in enumerate(seq):
                if st + i * bar / 8 < t1:
                    place(out, pluck(nfreq(m + 12)), st + i * bar / 8, 0.15 if i % 4 == 0 else 0.1)
        if kick:
            place(out, pluck(nfreq(ch[0] - 12), 2.0), st, 0.22)
            for b in range(4):
                place(out, thump(0.3, 55), st + b * bar / 4, 0.5)
                if sixteenths:
                    for s in range(4):
                        place(out, pluck(nfreq(ch[(b + s) % 3] + 24), 0.5), st + b * bar / 4 + s * bar / 16, 0.06)
        k += 1


def music():
    out = np.zeros(N)
    t = tt(2.4)
    drone = (np.sin(2 * np.pi * 55 * t) + 0.5 * np.sin(2 * np.pi * 82.4 * t)) * np.minimum(1, t / 0.3) \
        * np.minimum(1, (2.4 - t) / 0.8).clip(0)
    place(out, drone, 0.0, 0.3)
    section(out, 2.0, 31.2, SAD, arp=True)                      # the story: night, rain, wet clothes
    section(out, 33.04, 57.9, LIFT, arp=True, oct=0, pad_gain=0.08)   # the product and the happy photo
    section(out, 57.9, 70.4, SAD, arp=False, pad_gain=0.11)     # the realisation, rainy season
    section(out, 70.52, 78.0, LIFT, arp=False, kick=True, sixteenths=True, oct=0, pad_gain=0.08)  # CTA
    for m in (48, 55, 60, 64, 67):
        place(out, pad_note(nfreq(m), 2.4), 77.6, 0.1)
        place(out, pluck(nfreq(m + 12), 2.2), 77.5, 0.12)
    return band(out, hi=6000)


# ------------------------------------------------------------------ events (match wd_render.py timings)
WHOOSH = [1.8, 6.1, 9.2, 14.8, 17.2, 21.5, 24.55, 27.7, 30.9, 34.4, 36.4, 40.7, 44.3, 47.9, 49.4, 54.0, 57.7,
          61.3, 65.4, 67.0, 70.2, 71.3, 73.9]
IMPACT = [(0.0, 0.5), (0.7, 1.0), (5.2, 0.8), (13.54, 0.6), (33.04, 1.0), (35.44, 0.8), (43.38, 0.8),
          (60.42, 0.7), (70.52, 1.0)]
POPS = ([0.0, 2.04, 6.4, 6.58, 7.96, 15.18, 16.4, 17.5, 18.68, 19.62, 20.44, 22.6, 23.48, 23.72, 24.84]
        + [25.18 + 0.12 * i for i in range(5)] + [28.08, 28.3, 28.66, 28.85, 29.05, 29.25, 29.45, 29.92]
        + [31.4, 31.96, 32.2, 33.48, 34.74] + [37.06 + 0.1 * i for i in range(4)]
        + [37.32, 38.24, 39.72, 41.04, 42.24, 44.64, 44.84, 45.58, 46.76, 48.16, 50.0, 52.56, 53.54, 56.6,
           58.42, 59.62, 61.66, 62.14, 63.12, 64.3, 65.74, 66.3, 68.22, 68.6, 70.7, 71.78, 72.86, 74.16, 75.1,
           76.3, 77.0])
PINGS = [10.6, 12.56, 50.0, 55.44]
TICKS = ([29.38 + i * 0.09 for i in range(10)] + [48.3 + i * 0.15 for i in range(6)]
         + [62.14 + i * 0.1 for i in range(10)])
SHIMMER = [(33.04, 84), (52.56, 84), (56.6, 79), (70.52, 84), (77.0, 79)]
CLINK = [39.72, 71.93, 73.01]
TAPS = [74.5, 75.5]
RAIN = [(10.45, 0), (11.05, 1), (32.2, 1), (33.4, 0), (65.6, 0), (66.2, 1), (69.8, 1), (70.9, 0)]


def sfx():
    out = np.zeros(N)
    w = whoosh()
    for t in WHOOSH:
        place(out, w, t, 0.3)
    im = impact()
    for t, g in IMPACT:
        place(out, im, t, 0.55 * g)
    for i, t in enumerate(POPS):
        place(out, S.pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), t, 0.2)
    for t in PINGS:
        place(out, ping(), t, 0.4)
    place(out, ding(), 4.16, 0.45)
    place(out, alarm(1.1), 15.2, 0.35)
    for t in TICKS:
        place(out, tick(), t, 0.16)
    for t, r in SHIMMER:
        place(out, shimmer(r), t, 0.35)
    for t in CLINK:
        place(out, clink(), t, 0.35)
    for t in TAPS:
        place(out, tick(), t, 0.3)
        place(out, S.pop(0.07, 900, 600), t + 0.01, 0.25)
    place(out, hiss(2.6), 18.7, 0.18)              # iron steam
    place(out, heartbeat(), 64.3, 0.6)
    place(out, riser(1.45), 31.6, 0.3)             # into the reveal
    place(out, thunder(), 66.3, 0.7)
    # washer drum: a soft low whirr while the machine is on screen
    t = np.arange(N) / SR
    whirr = (np.sin(2 * np.pi * 48 * t) + 0.4 * np.sin(2 * np.pi * 96 * t + np.sin(2 * np.pi * 1.3 * t) * 2))
    whirr *= env_curve([(0, 0), (33.0, 0), (33.6, 0.18), (47.9, 0.18), (48.4, 0), (DUR, 0)])
    out += whirr
    return out


def rain_bed():
    x = band(rng.standard_normal(N), 700, 7000)
    drops = np.zeros(N)
    for t in rng.uniform(0, DUR, 2600):
        place(drops, tick() * rng.uniform(0.2, 0.6), t, 1.0)
    x = x / (np.abs(x).max() + 1e-9) + band(drops, lo=1500) * 0.5
    return x * env_curve([(0, 0)] + RAIN + [(DUR, 0)])


def load_voice():
    """Voice, cleaned and compressed so it sits loud and steady above the music."""
    af = ("highpass=f=70,acompressor=threshold=0.06:ratio=4:attack=4:release=120:makeup=2,"
          "equalizer=f=3000:t=q:w=1.2:g=2.5,alimiter=limit=0.95")
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", VOICE, "-af", af, "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[: min(N, len(v))] = v[:N]
    return out


def main():
    voice = load_voice()
    voice *= 0.6 / (np.percentile(np.abs(voice), 99.9) + 1e-9)
    a = np.abs(voice)
    hop = 441
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb = np.zeros_like(blocks)
    v = 0.0
    for i, b in enumerate(blocks):
        v = b if b > v else v * 0.93
        envb[i] = v
    env = np.pad(np.repeat(envb, hop), (0, N - len(envb) * hop), constant_values=0)
    speech = np.clip(env / 0.25, 0, 1)
    m = music()
    m *= 0.11 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = sfx()
    s *= 0.26 / (np.percentile(np.abs(s), 99.9) + 1e-9)
    r = rain_bed() * 0.05
    mixd = voice + m * (1 - 0.65 * speech) + s * (1 - 0.35 * speech) + r * (1 - 0.4 * speech)
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd *= fade
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(REPO, "output")
    os.makedirs(out, exist_ok=True)
    S.write_wav(os.path.join(out, "_wd_mix.wav"), mixd)
    S.write_wav(os.path.join(out, "_wd_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_wd_mix.wav, output/_wd_voice.wav")


if __name__ == "__main__":
    main()
