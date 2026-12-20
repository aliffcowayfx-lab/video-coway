#!/usr/bin/env python3
"""Music + sound effects for the Hawas Kobra video, synced to render.py's beats.

    python3 hawas-kobra/sound.py   -> output/_hk_music.wav  (music + SFX, no voice)
                                   -> output/_hk_mix.wav    (with the voiceover, if it exists)
                                   -> output/_hk_voice.wav  (voice only, padded)
Everything is synthesised here (no third-party audio), so it is safe to post. The music uses a
Hijaz-flavoured scale (D Phrygian dominant), a nod to the "snake charmer" cobra theme.
"""
import importlib.util
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import render  # noqa: E402  (word-synced beat times)

# reuse the synth building blocks of the first video (video/sound.py)
_spec = importlib.util.spec_from_file_location("coway_sound", os.path.join(REPO, "video", "sound.py"))
_cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cs)
SR, clink, impact, lowpass, nfreq = _cs.SR, _cs.clink, _cs.impact, _cs.lowpass, _cs.nfreq
pad_note, pluck, pop, riser, shimmer = _cs.pad_note, _cs.pluck, _cs.pop, _cs.riser, _cs.shimmer
tick, tt, whoosh, write_wav = _cs.tick, _cs.tt, _cs.whoosh, _cs.write_wav

EV = render.events()
DUR = EV["dur"]
N = int(SR * DUR)
VOICE = render.VOICE
rng = np.random.default_rng(5)


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    if i >= len(buf) or i + len(sig) <= 0:
        return
    if i < 0:
        sig, i = sig[-i:], 0
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


# ------------------------------------------------------------------ drums
def kick():
    t = tt(0.4)
    f = 48 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) + 0.15 * np.exp(-t * 200)


def clap():
    t = tt(0.25)
    nz = rng.standard_normal(len(t))
    nz = nz - lowpass(nz, 900)
    env = np.exp(-t * 22) + 0.6 * np.exp(-np.maximum(0, t - 0.012) * 30) * (t > 0.012)
    return nz * env * 0.5


def shaker():
    t = tt(0.07)
    nz = rng.standard_normal(len(t))
    nz = nz - lowpass(nz, 5000)
    return nz * np.exp(-t * 60) * 0.35


def darbuka(f=180):
    t = tt(0.3)
    return np.sin(2 * np.pi * f * t * (1 - 0.25 * t)) * np.exp(-t * 18) + 0.3 * rng.standard_normal(len(t)) * np.exp(-t * 90)


# ------------------------------------------------------------------ music
D = 50  # D3
SCALE = [0, 1, 4, 5, 7, 8, 10, 12]  # Phrygian dominant
CHORDS = [[0, 4, 7], [1, 5, 8], [-2, 1, 5], [0, 4, 7]]   # D, Eb, C-ish (Cm), D
BPM = 108
BEAT = 60 / BPM
BAR = 4 * BEAT
MOTIF = [0, 1, 4, 5, 7, 5, 4, 1, 0, 1, 4, 1, 0, -2, 0, None]  # 16ths, scale degrees in semitones


def music():
    out = np.zeros(N)
    t_drop = EV["drop"]
    # intro: tense drone + filtered motif that rises to the drop
    d = t_drop + 0.2
    t = tt(d)
    drone = (np.sin(2 * np.pi * nfreq(D - 12) * t) + 0.5 * np.sin(2 * np.pi * nfreq(D - 5) * t)) \
        * np.minimum(1, t / 0.2) * np.minimum(1, (d - t) / 0.3).clip(0)
    place(out, drone, 0.0, 0.25)
    k = 0
    while k * BEAT / 2 < t_drop - 0.1:
        m = MOTIF[(k * 2) % 16]
        if m is not None:
            place(out, pluck(nfreq(D + 12 + m), 0.5), k * BEAT / 2, 0.05 + 0.06 * (k * BEAT / 2) / t_drop)
        k += 1
    place(out, riser(1.2), t_drop - 1.2, 0.25)
    # groove from the reveal to the end
    end = DUR - 1.2
    b = 0
    while t_drop + b * BAR < end:
        st = t_drop + b * BAR
        ch = CHORDS[b % 4]
        for m in ch:
            place(out, pad_note(nfreq(D + m), BAR + 0.5), st, 0.07)
        for beat in range(4):
            bt = st + beat * BEAT
            if bt >= end:
                break
            place(out, kick(), bt, 0.55 if beat in (0, 2) else 0.0)
            if beat in (1, 3):
                place(out, clap(), bt, 0.35)
            place(out, pluck(nfreq(D - 12 + ch[0]), 0.6), bt, 0.22)        # bass
            for s in range(4):
                place(out, shaker(), bt + s * BEAT / 4, 0.5 if s % 2 else 0.25)
            if beat == 3:
                place(out, darbuka(220), bt + BEAT / 2, 0.25)
                place(out, darbuka(160), bt + 3 * BEAT / 4, 0.2)
        for i, m in enumerate(MOTIF):                                       # snake-charmer motif
            if m is not None and b % 2 == 0:
                place(out, pluck(nfreq(D + 24 + m), 0.4), st + i * BEAT / 4, 0.07 if i % 4 else 0.1)
        b += 1
    # final chord
    for m in (0, 4, 7, 12, 16):
        place(out, pad_note(nfreq(D + m), 2.4), end, 0.08)
        place(out, pluck(nfreq(D + 12 + m), 2.2), end, 0.1)
    return lowpass(out, 7000)


# ------------------------------------------------------------------ SFX
def coin_rain(t0):
    out = np.zeros(int(SR * 1.6))
    for i in range(14):
        place(out, clink(), rng.uniform(0.05, 1.1), rng.uniform(0.15, 0.35))
    return out


def ding():
    t = tt(0.9)
    return (np.sin(2 * np.pi * 1320 * t) + 0.4 * np.sin(2 * np.pi * 2640 * t)) * np.exp(-t * 6)


def sfx():
    out = np.zeros(N)
    w = whoosh()
    for t in EV["whoosh"]:
        place(out, w, t, 0.32)
    im = impact()
    for t, g in EV["impact"]:
        place(out, im, t, 0.55 * g)
    for i, t in enumerate(EV["pop"]):
        place(out, pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), t, 0.22)
    place(out, coin_rain(EV["coins"]), EV["coins"], 0.5)
    for t in EV["ding"]:
        place(out, ding(), t, 0.25)
    for t in EV["shimmer"]:
        place(out, shimmer(84), t, 0.35)
    r0, r1 = EV["riser"]
    place(out, riser(r1 - r0), r0, 0.25)
    tk = r0
    while tk < r1:                                   # clock ticking while the ring fills
        place(out, tick(), tk, 0.18)
        tk += 0.12
    for t in EV["taps"]:
        place(out, tick(), t, 0.3)
        place(out, pop(0.07, 900, 600), t + 0.01, 0.25)
    return out


def load_voice():
    if not os.path.exists(VOICE):
        return None
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", VOICE, "-ac", "1", "-ar", str(SR), "-f", "f32le",
                          "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[: min(N, len(v))] = v[:N]
    return out


def main():
    m = music()
    m *= 0.2 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = sfx()
    s *= 0.32 / (np.percentile(np.abs(s), 99.9) + 1e-9)
    fade = np.ones(N)
    fade[-int(SR * 0.8):] = np.linspace(1, 0, int(SR * 0.8))
    out = os.path.join(REPO, "output")
    os.makedirs(out, exist_ok=True)
    bed = (m + s) * fade
    write_wav(os.path.join(out, "_hk_music.wav"), bed * 0.95 / max(1e-9, np.abs(bed).max()))
    voice = load_voice()
    if voice is None:
        print("audio -> output/_hk_music.wav (no voiceover yet)")
        return
    voice *= 0.5 / (np.percentile(np.abs(voice), 99.9) + 1e-9)
    a = np.abs(voice)
    hop = 441
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb = np.zeros_like(blocks)
    v = 0.0
    for i, bl in enumerate(blocks):
        v = bl if bl > v else v * 0.93
        envb[i] = v
    env = np.pad(np.repeat(envb, hop), (0, N - len(blocks) * hop))
    duck = 1 - 0.6 * np.clip(env / 0.25, 0, 1)
    mixd = (voice + m * duck + s * (1 - 0.3 * np.clip(env / 0.25, 0, 1))) * fade
    write_wav(os.path.join(out, "_hk_mix.wav"), mixd * 0.95 / max(1e-9, np.abs(mixd).max()))
    write_wav(os.path.join(out, "_hk_voice.wav"), voice * 0.95 / max(1e-9, np.abs(voice).max()))
    print("audio -> output/_hk_mix.wav, output/_hk_voice.wav, output/_hk_music.wav")


if __name__ == "__main__":
    main()
