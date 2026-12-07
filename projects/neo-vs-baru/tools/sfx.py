#!/usr/bin/env python3
"""Synthesise every sound effect and the music bed from code (no third-party audio, safe to post).

    python3 tools/sfx.py   -> public/sfx/*.wav, public/music.wav
"""
import os
import subprocess
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "public", "sfx")
SR = 44100
rng = np.random.default_rng(7)


def tt(d):
    return np.arange(int(SR * d)) / SR


def lp(x, cutoff):
    """One-pole low-pass; cutoff in Hz, scalar or per-sample array."""
    c = np.broadcast_to(np.asarray(cutoff, float), x.shape)
    a = 1 - np.exp(-2 * np.pi * c / SR)
    y = np.empty_like(x); v = 0.0
    for i in range(len(x)):
        v += a[i] * (x[i] - v); y[i] = v
    return y


def hp(x, cutoff):
    return x - lp(x, cutoff)


def env(n, a, d, curve=4.0):
    """attack a seconds, then exponential decay over the rest."""
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4))
    rel = np.clip((t - a) / max(d, 1e-4), 0, None)
    return e * np.exp(-curve * rel)


def norm(x, peak=0.9):
    return x * peak / (np.abs(x).max() + 1e-9)


def save(name, x):
    os.makedirs(OUT, exist_ok=True)
    x = np.clip(x, -1, 1)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-c:a", "pcm_s16le", os.path.join(OUT, name + ".wav")], input=x.astype(np.float32).tobytes(), check=True)


# ---------------------------------------------------------------- effects
def whoosh(d=0.5, lo=300, hi=6000, up=False):
    t = tt(d); s = np.sin(np.pi * t / d) ** 2
    sweep = t / d if up else np.sin(np.pi * t / d)
    x = lp(rng.standard_normal(len(t)), lo + (hi - lo) * sweep ** 1.5)
    return norm(hp(x, 150) * s, 0.8)


def hit(d=1.2, f0=95, f1=38):
    t = tt(d)
    f = f1 + (f0 - f1) * np.exp(-t * 18)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    click = lp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 60)
    tail = lp(rng.standard_normal(len(t)), 600) * np.exp(-t * 6) * 0.35
    return norm(np.tanh(1.8 * (body + 0.6 * click + tail)), 0.95)


def stamp():
    t = tt(0.45)
    thud = np.sin(2 * np.pi * np.cumsum(140 * np.exp(-t * 10) + 55) / SR) * np.exp(-t * 14)
    slap = hp(rng.standard_normal(len(t)), 900) * np.exp(-t * 45)
    return norm(np.tanh(2.2 * (thud + 0.8 * slap)), 0.95)


def pop(f=700):
    t = tt(0.16)
    fr = f * (1 + 1.2 * np.exp(-t * 60))
    return norm(np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 32), 0.8)


def tick():
    t = tt(0.05)
    return norm(hp(rng.standard_normal(len(t)), 2500) * np.exp(-t * 180) + 0.5 * np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 120), 0.6)


def bell(freqs, d, decay=5.0, amps=None):
    t = tt(d); amps = amps or [1] * len(freqs)
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * decay * (1 + i * 0.35)) for i, (f, a) in enumerate(zip(freqs, amps)))


def coin(f=2093):
    t = tt(0.5)
    x = bell([f, f * 2.76, f * 5.4], 0.5, decay=7, amps=[1, 0.45, 0.2]) * np.minimum(1, t / 0.002)
    return norm(x, 0.7)


def coins(n=14, d=1.4):
    out = np.zeros(int(SR * d))
    for k in range(n):
        c = coin(rng.uniform(1700, 3300)) * rng.uniform(0.35, 1.0)
        i = int(rng.uniform(0, d - 0.5) * SR * (k / n) ** 0.7)
        out[i:i + len(c)] += c[:len(out) - i]
    return norm(out, 0.8)


def chaching():
    out = np.zeros(int(SR * 1.3))
    b = bell([2637, 3951, 5274], 1.2, decay=3.2, amps=[1, 0.6, 0.3])
    clack = hp(rng.standard_normal(int(SR * 0.08)), 1200) * np.exp(-tt(0.08) * 50)
    out[:len(clack)] += clack * 0.6
    out[int(0.07 * SR):int(0.07 * SR) + len(b)] += b[:len(out) - int(0.07 * SR)]
    c = coins(8, 1.0); out[int(0.12 * SR):int(0.12 * SR) + len(c)] += 0.5 * c[:len(out) - int(0.12 * SR)]
    return norm(out, 0.85)


def sparkle(d=1.0):
    out = np.zeros(int(SR * d))
    notes = [2093, 2637, 3136, 4186, 3520, 5274]
    for k, f in enumerate(notes):
        b = bell([f, f * 2], 0.6, decay=8, amps=[1, 0.3]) * 0.6
        i = int(k * 0.06 * SR); out[i:i + len(b)] += b[:len(out) - i]
    return norm(out, 0.6)


def riser(d=1.0):
    t = tt(d)
    f = 200 * (8 ** (t / d))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3
    noise = lp(rng.standard_normal(len(t)), 500 + 7000 * (t / d) ** 2) * 0.7
    return norm((tone + hp(noise, 200)) * (t / d) ** 2, 0.7)


def slash():
    t = tt(0.3)
    x = lp(rng.standard_normal(len(t)), 9000 - 7000 * t / 0.3)
    return norm(hp(x, 1500) * np.sin(np.pi * np.minimum(1, t / 0.3)) ** 0.5 * np.exp(-t * 6), 0.7)


def notif():
    out = np.zeros(int(SR * 0.9))
    for k, f in enumerate([1318.5, 1975.5]):
        b = bell([f, f * 2.0], 0.7, decay=6, amps=[1, 0.25]); i = int(k * 0.13 * SR)
        out[i:i + len(b)] += b[:len(out) - i]
    return norm(out, 0.7)


def clink():
    return norm(bell([1800, 4100, 6300], 0.45, decay=11, amps=[1, 0.7, 0.4]), 0.7)


def make_sfx():
    save("hit", hit()); save("hit_soft", hit(0.9, 80, 45) * 0.7)
    save("whoosh", whoosh()); save("whoosh_fast", whoosh(0.32, 500, 8000)); save("whoosh_up", whoosh(0.7, 200, 7000, up=True))
    save("stamp", stamp()); save("pop", pop()); save("pop_hi", pop(1100)); save("tick", tick())
    save("coin", coin()); save("coins", coins()); save("chaching", chaching()); save("sparkle", sparkle())
    save("riser", riser(0.95)); save("riser_long", riser(1.55)); save("slash", slash()); save("notif", notif()); save("clink", clink())


# ---------------------------------------------------------------- music bed (112 bpm, C major, I-V-vi-IV)
def music(dur=39.0, bpm=112):
    n = int(SR * dur); out = np.zeros(n); beat = 60 / bpm
    chords = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]
    bass = [36, 31, 33, 29]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    bar = 4 * beat
    nb = int(dur / beat) + 1
    kick = hit(0.35, 120, 45) * 0.9
    hat = tick() * 0.25
    for b in range(nb):
        t0 = b * beat; i = int(t0 * SR)
        if i >= n: break
        out[i:i + len(kick)] += kick[:n - i] * 0.55
        j = int((t0 + beat / 2) * SR)
        if j < n: out[j:j + len(hat)] += hat[:n - j]
    for k in range(int(dur / bar) + 1):
        ch = chords[k % 4]; t0 = k * bar; i = int(t0 * SR); L = int(bar * SR)
        if i >= n: break
        t = np.arange(min(L, n - i)) / SR
        pad = sum(sum(np.sin(2 * np.pi * hz(m) * h * t) / h ** 1.6 for h in (1, 2, 3)) for m in ch)
        pad *= np.minimum(1, t / 0.25) * np.minimum(1, (bar - t) / 0.2) * 0.07
        out[i:i + len(t)] += pad
        # plucky arpeggio on 8ths
        for s in range(8):
            m = ch[s % 3] + 12 * (1 + (s // 3) % 2); ts = t0 + s * beat / 2; j = int(ts * SR)
            if j >= n: break
            tp = tt(0.3)
            p = np.sin(2 * np.pi * hz(m) * tp) * np.exp(-tp * 14) * 0.06
            out[j:j + len(p)] += p[:n - j]
        # bass on beats 1 and 3
        for s in (0, 2):
            j = int((t0 + s * beat) * SR)
            if j >= n: break
            tb = tt(beat * 1.8)
            bb = np.sin(2 * np.pi * hz(bass[k % 4]) * tb) * np.exp(-tb * 2.2) * 0.22
            out[j:j + len(bb)] += bb[:n - j]
    out = lp(out, 9000)
    return norm(np.tanh(out * 1.4), 0.8)


if __name__ == "__main__":
    make_sfx()
    x = music()
    os.makedirs(os.path.join(ROOT, "public"), exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-c:a", "pcm_s16le", os.path.join(ROOT, "public", "music.wav")], input=x.astype(np.float32).tobytes(), check=True)
    print("sfx + music written")
