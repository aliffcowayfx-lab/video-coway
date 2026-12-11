#!/usr/bin/env python3
"""Sound design: synthesised SFX placed from the renderer's own timeline + an upbeat music bed,
ducked under the voiceover. Everything is generated from code (no third-party audio).

    python3 papan/sound.py   -> output/_mix.wav (voice + music + sfx), output/_voice.wav (voice only)

The SFX times come from papan/timeline.py (the same list the animation is drawn from), so every
marker squeak, pop, tick and whoosh lands on the frame where it is seen.
"""
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import timeline as TL  # noqa: E402

SR = 44100
DUR = TL.DUR
N = int(SR * DUR)
rng = np.random.default_rng(3)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    if i >= len(buf) or i + len(sig) <= 0:
        return
    if i < 0:
        sig, i = sig[-i:], 0
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def onepole(x, cutoff):
    """One-pole low-pass, vectorised for a fixed cutoff via scipy."""
    from scipy.signal import lfilter
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    return lfilter([a], [1, -(1 - a)], x)


def bandpass(x, lo, hi, order=2):
    from scipy.signal import butter, sosfilt
    sos = butter(order, [lo, hi], btype="band", fs=SR, output="sos")
    return sosfilt(sos, x)


def highpass(x, f, order=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(order, f, btype="high", fs=SR, output="sos"), x)


def lowpass(x, f, order=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(order, f, btype="low", fs=SR, output="sos"), x)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


def nfreq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ------------------------------------------------------------------ SFX
def scribble(d, seed=0, hard=False):
    """Felt-tip marker on a board: band-limited noise with stroke-by-stroke squeaks."""
    r = np.random.default_rng(seed)
    t = tt(d)
    nz = r.standard_normal(len(t))
    body = bandpass(nz, 1400, 5200) * 0.8 + bandpass(nz, 350, 1100) * 0.35
    # strokes: irregular 6-11 Hz bursts
    env = np.zeros(len(t))
    pos = 0.0
    while pos < d:
        ln = r.uniform(0.05, 0.16)
        a = r.uniform(0.55, 1.0)
        i0, i1 = int(pos * SR), int(min(d, pos + ln) * SR)
        seg = np.arange(i1 - i0) / max(1, i1 - i0)
        env[i0:i1] = np.maximum(env[i0:i1], a * np.sin(np.pi * seg) ** 0.6)
        pos += ln + r.uniform(0.0, 0.05)
    env = onepole(env, 60)
    # occasional little squeak (pen chirp)
    sq = np.zeros(len(t))
    for _ in range(int(d * 2.2)):
        t0 = r.uniform(0, max(0.01, d - 0.08))
        f = r.uniform(2600, 3600)
        tl = tt(0.06)
        place_arr = np.sin(2 * np.pi * (f + 900 * tl / 0.06) * tl) * np.sin(np.pi * tl / 0.06) ** 2
        i = int(t0 * SR)
        sq[i:i + len(tl)] += place_arr[: len(sq) - i] * 0.18
    fade = np.minimum(1, t / 0.02) * np.minimum(1, (d - t) / 0.04).clip(0)
    g = 1.25 if hard else 1.0
    return (norm(body) * env * g + sq) * fade


def whoosh(d=0.6, bright=1.0):
    t = tt(d)
    shape = np.sin(np.pi * t / d) ** 2
    nz = rng.standard_normal(len(t))
    lo = onepole(nz, 700)
    hi = bandpass(nz, 1500, 6000 * bright)
    x = norm(lo) * 0.7 + norm(hi) * 0.5 * np.sin(np.pi * t / d) ** 4
    return x * shape


def pop(d=0.11, f0=520, f1=1250):
    t = tt(d)
    f = f0 + (f1 - f0) * (t / d) ** 0.6
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 38) * np.minimum(1, t / 0.002)


def bubble(f=700):
    t = tt(0.14)
    fr = f * (1 + 1.4 * t / 0.14)
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.sin(np.pi * t / 0.14) ** 1.5


def bell(f, d=1.2, k=4.0):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-t * 6)
            + 0.18 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t * 9)) * np.exp(-t * k) * np.minimum(1, t / 0.002)


def ding():  # check mark
    out = np.zeros(int(SR * 1.0))
    place(out, bell(nfreq(88), 0.9, 5), 0, 0.7)
    place(out, bell(nfreq(95), 0.8, 6), 0.07, 0.5)
    return out


def chaching():  # price: coin clinks + register bell
    out = np.zeros(int(SR * 1.3))
    for i, (f, k) in enumerate([(2350, 14), (3720, 18), (5130, 24)]):
        tl = tt(0.35)
        place(out, np.sin(2 * np.pi * f * tl) * np.exp(-tl * k), 0.0 + 0.045 * i, 0.4)
    place(out, bell(nfreq(91), 1.2, 3.2), 0.14, 0.7)
    place(out, bell(nfreq(98), 1.0, 3.6), 0.14, 0.35)
    return out


def buzz():  # wrong / cross-out
    t = tt(0.32)
    x = np.sign(np.sin(2 * np.pi * 140 * t)) * 0.5 + np.sin(2 * np.pi * 147 * t) * 0.5
    return lowpass(x, 1800) * np.exp(-t * 6) * np.minimum(1, t / 0.01)


def thud(d=0.5, f=70):
    t = tt(d)
    sub = np.sin(2 * np.pi * np.cumsum(f + 60 * np.exp(-t * 20)) / SR) * np.exp(-t * 9)
    nz = lowpass(rng.standard_normal(len(t)), 1500) * np.exp(-t * 40)
    return np.tanh(1.5 * (sub + 0.6 * norm(nz)))


def stamp():
    out = np.zeros(int(SR * 0.7))
    place(out, thud(0.6, 60), 0, 1.0)
    tl = tt(0.06)
    place(out, rng.standard_normal(len(tl)) * np.exp(-tl * 60), 0, 0.5)
    return out


def sparkle():
    out = np.zeros(int(SR * 1.6))
    for i, m in enumerate([84, 88, 91, 96, 100]):
        place(out, bell(nfreq(m), 0.9, 6), i * 0.055, 0.28)
    return out


def tape():  # sticky tape rip for photos
    t = tt(0.22)
    nz = bandpass(rng.standard_normal(len(t)), 900, 7000)
    crack = (rng.random(len(t)) < 0.02) * rng.standard_normal(len(t)) * 3
    return norm(nz + crack) * np.sin(np.pi * t / 0.22) ** 0.5 * (1 - t / 0.22)


def swipe_up():
    t = tt(0.4)
    f = 300 + 1800 * (t / 0.4) ** 2
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.4) ** 2 * 0.5 + whoosh(0.4) * 0.6


def riser(d):
    t = tt(d)
    nz = bandpass(rng.standard_normal(len(t)), 400, 7000)
    tone = np.sin(2 * np.pi * np.cumsum(220 + 660 * (t / d) ** 2) / SR)
    return (0.6 * norm(nz) + 0.25 * tone) * (t / d) ** 2


def heartbeat():
    out = np.zeros(int(SR * 0.6))
    place(out, thud(0.3, 55), 0, 0.9)
    place(out, thud(0.3, 55), 0.22, 0.6)
    return out


def tick():
    t = tt(0.03)
    return rng.standard_normal(len(t)) * np.exp(-t * 300) * 0.5 + np.sin(2 * np.pi * 2900 * t) * np.exp(-t * 220)


SFX = {
    "pop": lambda: pop(), "bubble": lambda: bubble(), "ding": ding, "chaching": chaching, "buzz": buzz,
    "stamp": stamp, "sparkle": sparkle, "tape": tape, "whoosh": lambda: whoosh(0.6),
    "whoosh_big": lambda: whoosh(1.1, 0.8), "swipe": swipe_up, "heart": heartbeat, "tick": tick,
    "thud": lambda: thud(), "riser": lambda: riser(1.2),
}
GAIN = {"pop": 0.30, "bubble": 0.22, "ding": 0.32, "chaching": 0.34, "buzz": 0.22, "stamp": 0.55,
        "sparkle": 0.28, "tape": 0.22, "whoosh": 0.30, "whoosh_big": 0.36, "swipe": 0.3, "heart": 0.5,
        "tick": 0.22, "thud": 0.4, "riser": 0.28}


# ------------------------------------------------------------------ music: bright ukulele-ish groove
def ks_pluck(f, d=1.2, bright=0.5, seed=0):
    """Karplus-Strong plucked string."""
    r = np.random.default_rng(seed)
    n = int(SR * d)
    p = max(2, int(SR / f))
    buf = r.uniform(-1, 1, p)
    buf = onepole(buf, 2000 + 6000 * bright)
    out = np.zeros(n)
    idx = 0
    decay = 0.996
    # vectorised-ish loop over periods
    cur = buf.copy()
    pos = 0
    while pos < n:
        m = min(p, n - pos)
        out[pos:pos + m] = cur[:m]
        nxt = decay * 0.5 * (cur + np.roll(cur, -1))
        cur = nxt
        pos += p
        idx += 1
    return out * np.minimum(1, np.arange(n) / 80)


def kick():
    t = tt(0.35)
    return np.sin(2 * np.pi * np.cumsum(48 + 110 * np.exp(-t * 30)) / SR) * np.exp(-t * 10)


def shaker():
    t = tt(0.07)
    return highpass(rng.standard_normal(len(t)), 6000) * np.exp(-t * 60)


def snap():
    t = tt(0.18)
    nz = bandpass(rng.standard_normal(len(t)), 1200, 6000)
    return norm(nz) * np.exp(-t * 30) + 0.3 * np.sin(2 * np.pi * 220 * t) * np.exp(-t * 40)


def bass(f, d):
    t = tt(d)
    x = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)
    return x * np.minimum(1, t / 0.01) * np.exp(-t * 2.5)


CHORDS = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]  # C G Am F  (I V vi IV)


def music():
    out = np.zeros(N)
    bpm = 100
    beat = 60 / bpm
    bar = beat * 4
    start = 0.15
    nb = int((DUR - 1.5 - start) / bar) + 1
    # strum pattern (eighths): D . D U . U D U
    pattern = [1, 0, 1, 1, 0, 1, 1, 1]
    for b in range(nb):
        st = start + b * bar
        ch = CHORDS[b % 4]
        quiet = st < 1.0 or st > DUR - 3.5
        for e, on in enumerate(pattern):
            if not on:
                continue
            te = st + e * beat / 2
            if te > DUR - 2.2:
                continue
            g = 0.13 if e % 2 == 0 else 0.08
            notes = ch + [ch[0] + 12]
            for k, m in enumerate(notes if e % 2 == 0 else notes[::-1]):
                place(out, ks_pluck(nfreq(m), 0.9, 0.55, seed=b * 31 + e * 7 + k), te + k * 0.012, g)
        # bass on 1 and 3
        for q in (0, 2):
            place(out, bass(nfreq(ch[0] - 24), beat * 1.8), st + q * beat, 0.32)
        if not quiet:
            for q in range(4):
                place(out, kick(), st + q * beat, 0.42 if q % 2 == 0 else 0.28)
                if q % 2 == 1:
                    place(out, snap(), st + q * beat, 0.16)
                for s in range(2):
                    place(out, shaker(), st + q * beat + s * beat / 2 + beat / 4, 0.05)
        # little glockenspiel motif every 4 bars
        if b % 4 == 3 and not quiet:
            for i, m in enumerate([ch[2] + 24, ch[1] + 24, ch[0] + 24, ch[2] + 12]):
                place(out, bell(nfreq(m), 0.8, 5), st + 2 * beat + i * beat / 2, 0.05)
    # ending: ringing chord
    end = DUR - 2.4
    for k, m in enumerate([48, 55, 60, 64, 67, 72]):
        place(out, ks_pluck(nfreq(m), 2.2, 0.6, seed=900 + k), end + k * 0.025, 0.12)
    place(out, bell(nfreq(84), 1.8, 2.5), end, 0.06)
    return lowpass(out, 9000)


# ------------------------------------------------------------------ mix
def load_voice():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", TL.VOICE, "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    out = np.zeros(N)
    i0 = int(TL.VOICE_OFFSET * SR)
    m = min(N - i0, len(v))
    out[i0:i0 + m] = v[:m]
    return out


def write_wav(path, x):
    x16 = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-ac", "2", path], input=x16.tobytes(), check=True)


def sfx():
    out = np.zeros(N)
    ev = TL.sound_events()
    for i, (t0, kind, arg) in enumerate(ev):
        if kind == "write":
            d, hard = arg
            place(out, scribble(d, seed=i, hard=hard), t0, 0.12)
        else:
            place(out, SFX[kind](), t0, GAIN[kind])
    return out


def main():
    voice = load_voice()
    voice *= 0.5 / (np.percentile(np.abs(voice), 99.9) + 1e-9)
    a = np.abs(voice)
    hop = 441
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb = np.zeros_like(blocks)
    v = 0.0
    for i, b in enumerate(blocks):
        v = b if b > v else v * 0.95
        envb[i] = v
    env = np.repeat(envb, hop)
    env = np.pad(env, (0, N - len(env)), constant_values=0)
    talk = np.clip(env / 0.22, 0, 1)
    m = music()
    m *= 0.15 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = sfx()
    s *= 0.30 / (np.percentile(np.abs(s), 99.95) + 1e-9)
    mixd = voice + m * (1 - 0.5 * talk) + s * (1 - 0.25 * talk)
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mixd *= fade
    mixd *= 0.95 / max(1e-9, np.abs(mixd).max())
    outd = os.path.join(REPO, "output")
    os.makedirs(outd, exist_ok=True)
    write_wav(os.path.join(outd, "_mix.wav"), mixd)
    write_wav(os.path.join(outd, "_voice.wav"), voice * 0.95 / np.abs(voice).max())
    if "--parts" in sys.argv:
        write_wav(os.path.join(outd, "_music.wav"), m)
        write_wav(os.path.join(outd, "_sfx.wav"), s)
    print("audio -> output/_mix.wav, output/_voice.wav")


if __name__ == "__main__":
    main()
