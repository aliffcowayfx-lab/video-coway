#!/usr/bin/env python3
"""Sound for the whiteboard video: voiceover + marker scribbles + a light music bed.

    python3 video/sound.py   (needs output/_pen.json from render.py)
        -> output/_mix.wav    voice + marker sound + music
        -> output/_voice.wav  voice only
All music and effects are synthesised here, so there is nothing copyrighted in the mix.
"""
import json
import os
import subprocess

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SR = 44100
DUR = 41.0
N = int(SR * DUR)
rng = np.random.default_rng(7)


def tt(d):
    return np.arange(int(SR * d)) / SR


def place(buf, sig, t0, gain=1.0):
    i = int(t0 * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def nfreq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def pluck(f, d=1.2):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * t) * np.exp(-t * (2.5 + 2.0 * k)) / k ** 1.5 for k in range(1, 7))
    return s * np.minimum(1, t / 0.004)


def pad(f, d):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * f * (1 + det) * t + k) / k ** 2 for k in range(1, 5) for det in (-0.003, 0.003))
    return s * np.minimum(1, t / 0.4) * np.clip((d - t) / 0.6, 0, 1)


def music():
    """Light, friendly loop: C - G - Am - F, soft pad + ukulele-like plucks."""
    out = np.zeros(N)
    prog = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]
    bar = 2.4
    k = 0
    while k * bar < DUR:
        st, ch = k * bar, prog[k % 4]
        for m in ch:
            place(out, pad(nfreq(m - 12), bar + 0.5), st, 0.08)
        place(out, pluck(nfreq(ch[0] - 24), 2.0), st, 0.22)
        pattern = [0, 2, 1, 2, 0, 2, 1, 2]
        for i, p in enumerate(pattern):
            place(out, pluck(nfreq(ch[p] + 12), 0.6), st + i * bar / 8, 0.12 if i % 2 == 0 else 0.08)
        k += 1
    b, a = signal.butter(2, 5000 / (SR / 2))
    return signal.lfilter(b, a, out)


def scribble():
    """Marker-on-board noise that follows the pen speed recorded by render.py."""
    pen = json.load(open(os.path.join(ROOT, "output", "_pen.json")))
    fps, tr = pen["fps"], np.array(pen["pen"], float)
    sp = np.hypot(*np.diff(tr[:, :2], axis=0).T)
    sp = np.concatenate([[0], sp]) * tr[:, 2]
    env_f = np.clip(sp / 30.0, 0, 1) ** 0.7 * tr[:, 2]
    tf = np.arange(len(env_f)) / fps
    ts = np.arange(N) / SR
    env = np.interp(ts, tf, env_f)
    env = np.convolve(env, np.ones(400) / 400, mode="same")
    nz = rng.standard_normal(N)
    b, a = signal.butter(2, [1800 / (SR / 2), 7000 / (SR / 2)], btype="band")
    nz = signal.lfilter(b, a, nz)
    grain = 0.6 + 0.4 * np.sin(2 * np.pi * 23 * ts + 3 * np.sin(2 * np.pi * 3.1 * ts))   # squeak texture
    out = nz * env * grain
    # soft tap each time the pen touches down
    down = tr[:, 2]
    for i in np.where(np.diff(down) > 0)[0]:
        t = tt(0.05)
        place(out, rng.standard_normal(len(t)) * np.exp(-t * 120), (i + 1) / fps, 0.6)
    return out / (np.abs(out).max() + 1e-9)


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
    hop = 441
    a = np.abs(voice)
    blocks = a[: len(a) // hop * hop].reshape(-1, hop).max(1)
    envb, v = np.zeros_like(blocks), 0.0
    for i, b in enumerate(blocks):
        v = b if b > v else v * 0.93
        envb[i] = v
    env = np.pad(np.repeat(envb, hop), (0, N - len(blocks) * hop))
    duck = 1 - 0.5 * np.clip(env / 0.25, 0, 1)
    m = music()
    m *= 0.13 / (np.percentile(np.abs(m), 99.5) + 1e-9)
    s = scribble() * 0.07
    mix = voice + m * duck + s
    fade = np.ones(N)
    fade[-int(SR * 1.2):] = np.linspace(1, 0, int(SR * 1.2))
    mix *= fade
    mix *= 0.95 / np.abs(mix).max()
    out = os.path.join(ROOT, "output")
    write_wav(os.path.join(out, "_mix.wav"), mix)
    write_wav(os.path.join(out, "_voice.wav"), voice * 0.95 / np.abs(voice).max())
    print("audio -> output/_mix.wav, output/_voice.wav")


if __name__ == "__main__":
    main()
