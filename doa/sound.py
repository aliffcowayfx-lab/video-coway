#!/usr/bin/env python3
"""Sound for the doa video: the voiceover made louder and clearer, a soft ambient pad (sustained
tones only: no melody, no beat) and synthesised effects timed to doa/render.py.

    python3 doa/sound.py   -> doa/output/_mix.wav    (voice + ambience + effects, -14 LUFS)
                           -> doa/output/_voice.wav  (voice only, -14 LUFS)
Everything is generated from code (no third-party audio).
"""
import json
import os
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
SR = 44100
DUR = 31.0
N = int(SR * DUR)
rng = np.random.default_rng(5)
TARGET_LUFS, TARGET_TP = -14.0, -1.0


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def lowpass(x, cutoff):
    cutoff = np.broadcast_to(np.asarray(cutoff, float), x.shape)
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    v = 0.0
    for i in range(len(x)):
        v += a[i] * (x[i] - v)
        y[i] = v
    return y


def nfreq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ------------------------------------------------------------------ effects
def whoosh(d=0.6):
    t = tt(d)
    shape = np.sin(np.pi * t / d) ** 2
    x = lowpass(rng.standard_normal(len(t)), 300 + 4500 * np.sin(np.pi * t / d) ** 1.5)
    x -= lowpass(x, 200)
    return x * shape / (np.abs(x).max() + 1e-9)


def boom(d=2.4):
    t = tt(d)
    f = 34 + 40 * np.exp(-t * 6)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.8)
    nz = lowpass(rng.standard_normal(len(t)), 1200) * np.exp(-t * 14)
    return np.tanh(1.4 * (sub + 0.6 * nz / (np.abs(nz).max() + 1e-9))) * 0.9


def bell(f, d=2.5):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 2.5)
            + 0.15 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t * 5)) * np.exp(-t * 2.2) \
        * np.minimum(1, t / 0.002)


def chime(root):
    out = np.zeros(int(SR * 3.0))
    for i, m in enumerate([0, 7, 12, 19]):
        place(out, bell(nfreq(root + m)), i * 0.06, 0.3 / (1 + 0.3 * i))
    return out


def sparkle_sfx(d=1.4):
    out = np.zeros(int(SR * d))
    for i in range(14):
        place(out, bell(nfreq(rng.integers(88, 100)), 0.5), rng.uniform(0, d - 0.5), 0.12)
    return out


def riser(d):
    t = tt(d)
    nz = lowpass(rng.standard_normal(len(t)), 200 + 5000 * (t / d) ** 2)
    tone = np.sin(2 * np.pi * np.cumsum(140 + 500 * (t / d) ** 2) / SR)
    return (0.6 * nz / (np.abs(nz).max() + 1e-9) + 0.3 * tone) * (t / d) ** 2.2


def soft_pop(f0=500, f1=1100):
    t = tt(0.1)
    f = f0 + (f1 - f0) * t / 0.1
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 40)


# ------------------------------------------------------------------ ambient pad (sustained tones)
def pad_note(f, d, att=1.2, rel=1.5):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * (1 + det) * t + k * 1.3) / k ** 2.2
            for k in range(1, 5) for det in (-0.003, 0.0, 0.003))
    trem = 1 + 0.08 * np.sin(2 * np.pi * 0.2 * t)
    env = np.minimum(1, t / att) * np.clip((d - t) / rel, 0, 1)
    return s * env * trem


SECTIONS = [  # (start, end, midi notes) - slow drones that follow the story
    (0.0, 3.4, [38, 45, 50]),
    (3.0, 12.8, [38, 45, 50, 53, 57]),
    (12.4, 27.6, [41, 48, 53, 57, 60]),
    (27.2, 31.0, [38, 45, 50, 54, 57, 62]),
]


def ambience():
    out = np.zeros(N)
    for s, e, notes in SECTIONS:
        for m in notes:
            place(out, pad_note(nfreq(m), e - s + 0.4), s, 0.12 if m < 48 else 0.08)
    # soft air / night wind
    air = lowpass(rng.standard_normal(N), 900)
    air -= lowpass(air, 150)
    out += 0.05 * air / (np.abs(air).max() + 1e-9)
    return lowpass(out, 5000)


# ------------------------------------------------------------------ events (match render.py)
DOA_T = [14.76, 16.42, 17.98, 19.70, 21.56, 23.16, 25.18]


def fly_time(i):
    n = DOA_T[i + 1] if i + 1 < len(DOA_T) else 27.3
    return min(DOA_T[i] + 1.2, n - 0.42)


def sfx():
    out = np.zeros(N)
    w = whoosh()
    for t in [2.0, 2.8, 6.4, 12.25, 14.4, 27.05]:
        place(out, w, t, 0.35)
    for i in range(len(DOA_T)):
        place(out, whoosh(0.45), fly_time(i) - 0.05, 0.22)
    b = boom()
    for t, g in [(2.45, 1.0), (8.16, 0.6), (12.54, 0.5), (27.42, 1.0)]:
        place(out, b, t, 0.6 * g)
    for t, root in [(3.7, 74), (4.94, 77), (5.95, 81), (10.98, 79), (27.42, 74), (29.75, 81)]:
        place(out, chime(root), t, 0.5)
    for i, t in enumerate(DOA_T):
        place(out, chime([74, 76, 77, 79, 81, 83, 86][i]), t, 0.42)
        place(out, soft_pop(), t, 0.15)
    for i in range(5):
        place(out, soft_pop(450 + 40 * i, 900 + 50 * i), 9.3 + i * 0.13, 0.12)
    place(out, riser(0.9), 1.55, 0.3)
    place(out, riser(1.2), 26.22, 0.3)
    place(out, sparkle_sfx(), 25.5, 0.6)
    place(out, sparkle_sfx(), 10.98, 0.4)
    return out


# ------------------------------------------------------------------ voice + mastering
def load_voice():
    """Voiceover, cleaned and brought forward: high-pass, gentle EQ presence, compression."""
    af = ("highpass=f=75,equalizer=f=3000:t=q:w=1.2:g=2.5,"
          "acompressor=threshold=-24dB:ratio=3:attack=5:release=150:makeup=6dB,"
          "alimiter=limit=0.9")
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "assets", "voiceover.mp3"),
                          "-af", af, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    out[: min(N, len(v))] = v[:N]
    return out


def write_raw(path, x):
    x16 = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-ac", "2", path], input=x16.tobytes(), check=True)


def loudnorm(src, dst):
    """Two-pass EBU R128 normalisation to the platforms' level (-14 LUFS)."""
    flt = f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=9"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", src, "-af", flt + ":print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    flt2 = (f"{flt}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
            f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-af", flt2, "-ar", "48000", dst], check=True)
    os.remove(src)


def main():
    os.makedirs(OUT, exist_ok=True)
    voice = load_voice()
    voice *= 0.6 / (np.percentile(np.abs(voice), 99.9) + 1e-9)
    a = np.abs(voice)
    hop = 441
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb = np.zeros_like(blocks)
    v = 0.0
    for i, b in enumerate(blocks):
        v = b if b > v else v * 0.94
        envb[i] = v
    env = np.pad(np.repeat(envb, hop), (0, 0))
    env = np.pad(env, (0, max(0, N - len(env))))[:N]
    talk = np.clip(env / 0.25, 0, 1)
    amb = ambience()
    amb *= 0.13 / (np.percentile(np.abs(amb), 99.5) + 1e-9)
    s = sfx()
    s *= 0.30 / (np.percentile(np.abs(s), 99.9) + 1e-9)
    mixd = voice + amb * (1 - 0.5 * talk) + s * (1 - 0.35 * talk)
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2)) ** 1.5
    mixd *= fade
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    write_raw(os.path.join(OUT, "_mix_raw.wav"), mixd)
    write_raw(os.path.join(OUT, "_voice_raw.wav"), voice * 0.95 / np.abs(voice).max())
    loudnorm(os.path.join(OUT, "_mix_raw.wav"), os.path.join(OUT, "_mix.wav"))
    loudnorm(os.path.join(OUT, "_voice_raw.wav"), os.path.join(OUT, "_voice.wav"))
    print("audio -> doa/output/_mix.wav, doa/output/_voice.wav")


if __name__ == "__main__":
    main()
