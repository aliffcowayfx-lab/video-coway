#!/usr/bin/env python3
"""Music + sound design for the aircon video, all synthesised (no third-party audio), on the
120 BPM grid in timeline.py and ducked under the voiceover.

    python3 aircon/sound.py   -> output/_ac_mix.wav    (voice + music + sfx)
                              -> output/_ac_voice.wav  (voice only, padded)
"""
import importlib.util
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import timeline as TL  # noqa: E402

# reuse the synth primitives of the first video (whoosh, impact, pop, bell, pluck, pad ...)
_spec = importlib.util.spec_from_file_location("base_sound", os.path.join(REPO, "video", "sound.py"))
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)
SR, tt, place, lowpass, nfreq = B.SR, B.tt, B.place, B.lowpass, B.nfreq

DUR = TL.DUR
N = int(SR * DUR)
rng = np.random.default_rng(3)


# ------------------------------------------------------------------ drums
def kick(d=0.45):
    t = tt(d)
    f = 48 + 120 * np.exp(-t * 32)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    click = rng.standard_normal(len(t)) * np.exp(-t * 400) * 0.35
    return np.tanh(1.8 * (body + click))


def _hp(x, fc):
    return x - lowpass(x, fc)


def clap(d=0.35):
    t = tt(d)
    nz = _hp(lowpass(rng.standard_normal(len(t)), 5200), 900)
    env = np.zeros(len(t))
    for o in (0.0, 0.011, 0.022):
        i = int(o * SR)
        env[i:] += np.exp(-t[: len(t) - i] * 90)
    env += np.exp(-t * 16) * 0.5
    return nz * env / (np.abs(nz * env).max() + 1e-9)


def snare(d=0.2):
    t = tt(d)
    nz = _hp(rng.standard_normal(len(t)), 1500) * np.exp(-t * 28)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)
    x = nz * 0.8 + tone * 0.6
    return x / (np.abs(x).max() + 1e-9)


def hat(d=0.09, k=70):
    t = tt(d)
    x = _hp(rng.standard_normal(len(t)), 7500) * np.exp(-t * k)
    return x / (np.abs(x).max() + 1e-9)


def crash(d=2.4):
    t = tt(d)
    x = _hp(rng.standard_normal(len(t)), 5000) * np.exp(-t * 2.2)
    return x / (np.abs(x).max() + 1e-9)


def reverse_swell(d=0.6):
    return crash(d)[::-1] * np.linspace(0, 1, int(SR * d)) ** 2


# ------------------------------------------------------------------ synths
def saw(f, d, nh=14, det=(0.0,)):
    t = tt(d)
    out = np.zeros(len(t))
    for dv in det:
        ff = f * (1 + dv)
        ph = rng.uniform(0, 6.28)
        for k in range(1, nh + 1):
            if k * ff > 9000:
                break
            out += np.sin(2 * np.pi * k * ff * t + ph * k) / k
    return out / len(det)


def bass_note(f, d):
    t = tt(d)
    x = np.tanh(1.5 * saw(f, d, nh=8))
    return x * np.minimum(1, t / 0.005) * np.minimum(1, (d - t) / 0.03).clip(0)


def supersaw(notes, d):
    t = tt(d)
    x = sum(saw(nfreq(m), d, nh=10, det=(-0.012, -0.005, 0.0, 0.006, 0.013)) for m in notes)
    return x * np.minimum(1, t / 0.02) * np.minimum(1, (d - t) / 0.25).clip(0) / len(notes)


def stab(notes, d=0.22):
    t = tt(d)
    return supersaw(notes, d) * np.exp(-t * 9)


def alarm(d):
    t = tt(d)
    tone = np.sign(np.sin(2 * np.pi * 2100 * t)) * 0.4 + np.sin(2 * np.pi * 2100 * t) * 0.6
    gate = (np.sin(2 * np.pi * 14 * t) > 0).astype(float)
    return tone * gate * 0.5


def fan_noise(d, lvl_at):
    t = tt(d)
    x = lowpass(rng.standard_normal(len(t)), 900)
    x /= np.abs(x).max() + 1e-9
    lv = np.array([lvl_at(TL.FAN[0] + s) for s in t])
    hum = np.sin(2 * np.pi * (28 + 18 * lv) * t * 3) * 0.3
    return (x * (0.35 + 0.25 * lv) + hum * lv * 0.4) * np.minimum(1, t / 0.3) * np.minimum(1, (d - t) / 0.3)


def glitch_burst(d=0.25):
    x = rng.standard_normal(int(SR * d))
    x = np.repeat(x[::60], 60)[: int(SR * d)]  # sample-and-hold "bitcrush"
    return x * (np.sin(2 * np.pi * 35 * tt(d)) > 0) * 0.6


# ------------------------------------------------------------------ music
MINOR = [[57, 60, 64], [53, 57, 60], [50, 53, 57], [52, 56, 59]]   # Am F Dm E
MAJOR = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]   # C G Am F
BAR = 4 * TL.STEP


def section_chords(t0, t1, prog_, bar=BAR):
    out, k = [], 0
    while t0 + k * bar < t1 - 1e-6:
        out.append((t0 + k * bar, min(bar, t1 - (t0 + k * bar)), prog_[k % len(prog_)]))
        k += 1
    return out


def music():
    drums = np.zeros(N)
    synth = np.zeros(N)
    K, C, S, Hh, Ho = kick(), clap(), snare(), hat(), hat(0.3, 14)
    soft = set(x for x in TL.KICKS if TL.BREAK[0] <= x < TL.BREAK[1])
    for x in TL.KICKS:
        place(drums, K, x, 0.45 if x in soft else (1.0 if x not in TL.HOOK_HITS else 1.15))
    for x in TL.CLAPS:
        place(drums, C, x, 0.55)
    for i, x in enumerate(TL.HATS):
        drop = TL.DROP[0] <= x < TL.DROP[1]
        place(drums, Ho if (drop and i % 2 == 1) else Hh, x, 0.22 if drop else 0.16)
    for a, b in (TL.BUILD, TL.FINAL_BUILD):
        for x in [r for r in TL.ROLLS if a <= r < b]:
            place(drums, S, x, 0.2 + 0.5 * (x - a) / (b - a))
    for x in (TL.DROP[0], 44.86, TL.FINAL_HIT):
        place(drums, crash(), x, 0.45)
    for x in (TL.DROP[0], TL.FINAL_HIT):
        place(drums, reverse_swell(0.6), x - 0.6, 0.5)

    # hook: low drone + riser into "Apa yang tak kena?"
    t = tt(3.7)
    place(synth, (np.sin(2 * np.pi * 55 * t) + 0.4 * np.sin(2 * np.pi * 82.4 * t)) * np.minimum(1, t / 0.1), 0.0, 0.5)
    place(synth, B.riser(0.9), 2.8, 0.35)
    place(synth, B.riser(0.55), 4.65, 0.3)
    # tense minor groove: pumping 8th-note bass + dark pad
    for a, b in TL.GROOVE + [TL.THINK]:
        for st, d, ch in section_chords(a, b, MINOR):
            for m in ch:
                place(synth, B.pad_note(nfreq(m - 12), d + 0.3), st, 0.08)
            if (a, b) != TL.THINK:
                for k in range(int(round(d / (TL.STEP / 2)))):
                    place(synth, bass_note(nfreq(ch[0] - 24), TL.STEP / 2 * 0.9), st + k * TL.STEP / 2, 0.32)
                place(synth, stab([m + 12 for m in ch]), st, 0.16)
            else:
                for k, m in enumerate([ch[0], ch[1], ch[2], ch[1]] * 2):
                    place(synth, B.pluck(nfreq(m + 12), 0.8), st + k * TL.STEP / 2, 0.1)
    # build: held bass + riser
    place(synth, B.riser(TL.BUILD[1] - TL.BUILD[0]), TL.BUILD[0], 0.55)
    for st, d, ch in section_chords(TL.BUILD[0], TL.BUILD[1], [[52, 56, 59]]):
        for k in range(int(d / (TL.STEP / 2))):
            place(synth, bass_note(nfreq(40), TL.STEP / 2 * 0.9), st + k * TL.STEP / 2, 0.22 + 0.15 * (st - 31.8) / 3)
    # the drop: supersaw chords, 8th-note bass, 16th pluck arpeggio
    for st, d, ch in section_chords(*TL.DROP, MAJOR):
        place(synth, supersaw(ch + [ch[0] + 12], d + 0.1), st, 0.34)
        for k in range(int(round(d / (TL.STEP / 2)))):
            place(synth, bass_note(nfreq(ch[0] - 24), TL.STEP / 2 * 0.9), st + k * TL.STEP / 2, 0.36)
        for k in range(int(round(d / (TL.STEP / 4)))):
            m = (ch + [ch[0] + 12])[k % 4] + 12
            place(synth, B.pluck(nfreq(m), 0.4), st + k * TL.STEP / 4, 0.07)
    # dreamy breakdown
    for st, d, ch in section_chords(*TL.BREAK, MAJOR):
        for m in ch:
            place(synth, B.pad_note(nfreq(m), d + 0.6), st, 0.1)
        for k, m in enumerate([ch[0], ch[2], ch[1] + 12, ch[2]] * 2):
            place(synth, B.bell(nfreq(m + 12), 1.2), st + k * TL.STEP / 2, 0.06)
        if st >= 52.24:
            place(synth, bass_note(nfreq(ch[0] - 24), d * 0.95), st, 0.18)
    # final build + hit
    place(synth, B.riser(TL.FINAL_BUILD[1] - TL.FINAL_BUILD[0]), TL.FINAL_BUILD[0], 0.5)
    for st, d, ch in section_chords(*TL.FINAL_BUILD, [[53, 57, 60], [55, 59, 62]], bar=1.33):
        place(synth, B.pad_note(nfreq(ch[0]), d + 0.3), st, 0.12)
        place(synth, B.pad_note(nfreq(ch[2]), d + 0.3), st, 0.1)
    fin = supersaw([48, 55, 60, 64, 67], DUR - TL.FINAL_HIT)
    place(synth, fin * np.exp(-tt(DUR - TL.FINAL_HIT) * 0.9), TL.FINAL_HIT, 0.5)
    place(synth, bass_note(nfreq(36), 1.6) * np.exp(-tt(1.6) * 2), TL.FINAL_HIT, 0.5)

    # sidechain pump from the kicks (the "EDM breathing")
    pump = np.ones(N)
    for x in TL.KICKS:
        i = int(x * SR)
        n = min(N - i, int(0.4 * SR))
        if n > 0:
            pump[i:i + n] = np.minimum(pump[i:i + n], 1 - 0.65 * np.exp(-tt(n / SR) * 9))
    # hard stop on "batal" and a breath before the drop
    gate = np.ones(N)
    for a, b in ((TL.STOP, 27.4), (34.98, TL.DROP[0])):
        gate[int(a * SR):int(b * SR)] = 0
    gate = np.convolve(gate, np.ones(220) / 220, mode="same")
    return (synth * pump + drums) * gate, drums


def sfx():
    out = np.zeros(N)
    w = B.whoosh()
    for x in TL.WHOOSH:
        place(out, w, x, 0.3)
    place(out, B.whoosh(1.0), TL.DROP[0] - 0.5, 0.5)
    im = B.impact()
    for x, g in TL.IMPACTS:
        place(out, im, x, 0.5 * g)
    for i, x in enumerate(TL.POPS):
        place(out, B.pop(f0=420 + 40 * (i % 5), f1=1000 + 60 * (i % 4)), x, 0.2)
    for i, x in enumerate(TL.STARS):
        place(out, B.bell(nfreq(84 + [0, 2, 4, 7, 12][i]), 1.0), x, 0.35)
    for x in TL.TOGGLES:
        place(out, B.tick(), x, 0.5)
        place(out, B.pop(0.06, 1200, 700), x, 0.25)
    for x in TL.CLOCK_FLIPS:
        place(out, B.tick(), x, 0.4)
    for k in range(4):
        place(out, B.clink(), 44.86 + 0.06 * k, 0.4)
    place(out, alarm(TL.ALARM[1] - TL.ALARM[0]), TL.ALARM[0], 0.22)
    lv = lambda s: 0.33 if s < 7.12 else 0.55 if s < 7.58 else 0.8 if s < 7.86 else 1.0  # noqa: E731
    place(out, fan_noise(TL.FAN[1] - TL.FAN[0], lv), TL.FAN[0], 0.35)
    for x in (3.66, 4.32):
        place(out, glitch_burst(), x, 0.3)
    for x, r in ((TL.DROP[0], 84), (41.84, 91), (TL.FINAL_HIT, 79)):
        place(out, B.shimmer(r), x, 0.35)
    return out


def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "assets", "voiceover.mp3"),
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
        v = b if b > v else v * 0.93
        envb[i] = v
    env = np.pad(np.repeat(envb, hop), (0, N - len(blocks) * hop))
    talk = np.clip(env / 0.25, 0, 1)
    m, _ = music()
    m *= 0.17 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = sfx()
    s *= 0.24 / (np.percentile(np.abs(s), 99.9) + 1e-9)
    mixd = voice + m * (1 - 0.55 * talk) + s * (1 - 0.3 * talk)
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd = np.tanh(mixd * 1.3) / 1.3 * fade  # gentle saturation keeps the peaks in check
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    out = os.path.join(REPO, "output")
    os.makedirs(out, exist_ok=True)
    write_wav(os.path.join(out, "_ac_mix.wav"), mixd)
    write_wav(os.path.join(out, "_ac_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_ac_mix.wav, output/_ac_voice.wav")


if __name__ == "__main__":
    main()
