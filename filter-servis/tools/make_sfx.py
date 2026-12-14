"""Synthesise the film's sound effects (no third-party audio, so no licence issues).

Run from the project folder:  python3 tools/make_sfx.py
Writes 48 kHz mono WAVs into assets/sfx/. Every effect starts on its transient
(t = 0) except the riser, which builds into its last frame.
Swap any file for a sound you prefer; keep the name or update index.html.
"""
import os
import wave

import numpy as np

SR = 48000
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "sfx")
rng = np.random.default_rng(7)  # seeded: the same files every run


def t_axis(sec):
    return np.arange(int(sec * SR)) / SR


def lowpass(x, cutoff):
    """One-pole low-pass, cutoff may be an array (per-sample sweep)."""
    cutoff = np.broadcast_to(np.asarray(cutoff, float), x.shape)
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a[i]) * x[i] + a[i] * acc
        y[i] = acc
    return y


def highpass(x, cutoff):
    return x - lowpass(x, cutoff)


def bandpass(x, lo, hi):
    return lowpass(highpass(x, lo), hi)


def save(name, x, peak_db=-1.5):
    x = np.asarray(x, float)
    x = x / (np.max(np.abs(x)) + 1e-9) * 10 ** (peak_db / 20)
    fade = int(0.004 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)
    pcm = (x * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", name, f"{len(x) / SR:.2f}s")


def whoosh(sec, f0, f1, seed):
    r = np.random.default_rng(seed)
    t = t_axis(sec)
    n = r.standard_normal(len(t))
    sweep = f0 * (f1 / f0) ** (t / sec)
    body = bandpass(n, sweep * 0.5, sweep * 1.6)
    env = np.sin(np.pi * np.clip(t / sec, 0, 1)) ** 2.2
    # fast attack so the transient sits near the start
    env *= np.clip(t / 0.03, 0, 1)
    return body * env


def impact(sec=1.1):
    t = t_axis(sec)
    # pitched-down sub thump (sweeps 110 -> 38 Hz) + noisy crack on top
    f = 38 + 72 * np.exp(-t * 18)
    phase = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(phase) * np.exp(-t * 4.2)
    crack = bandpass(rng.standard_normal(len(t)), 900, 6000) * np.exp(-t * 38)
    body = lowpass(rng.standard_normal(len(t)), 400) * np.exp(-t * 9) * 2.2
    return np.tanh(1.8 * (sub * 1.0 + crack * 0.55 + body * 0.35))


def pop(sec=0.16):
    t = t_axis(sec)
    f = 900 * np.exp(-t * 30) + 250
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45)
    click = bandpass(rng.standard_normal(len(t)), 2000, 9000) * np.exp(-t * 400)
    return s + 0.4 * click


def shutter(sec=0.32):
    t = t_axis(sec)
    n = rng.standard_normal(len(t))
    hit1 = bandpass(n, 1500, 9000) * np.exp(-t * 160)
    t2 = np.clip(t - 0.085, 0, None)
    hit2 = bandpass(np.roll(n, 999), 1200, 7000) * np.exp(-t2 * 120) * (t >= 0.085)
    thunk = np.sin(2 * np.pi * 160 * t) * np.exp(-t * 60) * 0.5
    return hit1 + 0.8 * hit2 + thunk


def riser(sec=0.9):
    t = t_axis(sec)
    n = rng.standard_normal(len(t))
    sweep = 300 * (9000 / 300) ** (t / sec)
    body = bandpass(n, sweep * 0.6, sweep * 1.4)
    env = (t / sec) ** 2.5
    return body * env


def sparkle(sec=1.2):
    """Bright noise glints (no tones) for the 'clean' reveal."""
    t = t_axis(sec)
    out = np.zeros(len(t))
    hiss = highpass(rng.standard_normal(len(t)), 6000)
    for k in range(14):
        start = 0.02 + k * 0.065 + rng.uniform(0, 0.03)
        tt = np.clip(t - start, 0, None)
        out += hiss * np.exp(-tt * 55) * (t >= start) * (0.9 - k * 0.04)
    swell = whoosh(sec, 2500, 9000, 11) * 0.5
    return out + swell


def thud(sec=0.35):
    t = t_axis(sec)
    s = np.sin(2 * np.pi * (70 + 60 * np.exp(-t * 30)) * t) * np.exp(-t * 16)
    tick = bandpass(rng.standard_normal(len(t)), 300, 2500) * np.exp(-t * 90)
    return s + 0.5 * tick


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    save("impact.wav", impact(), peak_db=-1.0)
    save("whoosh-a.wav", whoosh(0.45, 400, 5000, 1))
    save("whoosh-b.wav", whoosh(0.38, 5000, 600, 2))
    save("whoosh-c.wav", whoosh(0.55, 250, 3500, 3))
    save("pop.wav", pop(), peak_db=-3)
    save("shutter.wav", shutter(), peak_db=-2)
    save("riser.wav", riser(), peak_db=-3)
    save("sparkle.wav", sparkle(), peak_db=-4)
    save("thud.wav", thud(), peak_db=-2)
