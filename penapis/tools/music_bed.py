"""Soft placeholder music bed, written from code (no third-party audio), pre-ducked under the voice.

Story (0-29.7 s): warm pad + gentle plucks. Offer (29.7 s on): brighter chords and a soft kick.
Writes assets/music_bed.wav. Swap in a real track (or a TikTok trending sound) for the final if you like.
"""
import subprocess
import numpy as np

SR = 44100
DUR = 58.7
N = int(SR * DUR)
BPM = 100
BEAT = 60 / BPM
BAR = 4 * BEAT
LIFT_AT = 29.7


def tt(d): return np.arange(int(SR * d)) / SR
def f(m): return 440.0 * 2 ** ((m - 69) / 12)


def place(buf, sig, t0, g):
    i = int(t0 * SR); j = min(len(buf), i + len(sig))
    if i < len(buf): buf[i:j] += sig[: j - i] * g


def pad(fr, d):
    t = tt(d)
    s = sum(np.sin(2 * np.pi * k * fr * (1 + det) * t + k) / k ** 2 for k in range(1, 5) for det in (-.003, .003))
    return s * np.minimum(1, t / .6) * np.minimum(1, (d - t) / .7).clip(0)


def pluck(fr, d=1.0):
    t = tt(d)
    return sum(np.sin(2 * np.pi * k * fr * t) * np.exp(-t * (3 + 2 * k)) / k ** 1.5 for k in range(1, 6)) * np.minimum(1, t / .004)


def kick():
    t = tt(.35)
    return np.sin(2 * np.pi * (50 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 9)


STORY = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]   # Am F C G
LIFT = [[48, 52, 55], [55, 59, 62], [57, 60, 64], [53, 57, 60]]    # C G Am F

out = np.zeros(N)
k, st = 0, 0.0
while st < DUR - 1:
    lift = st >= LIFT_AT
    ch = (LIFT if lift else STORY)[k % 4]
    for m in ch:
        place(out, pad(f(m - (0 if lift else 12)), BAR + .7), st, .09)
    place(out, pluck(f(ch[0] - 12), 1.8), st, .22)
    for i in range(8):
        if st >= 3.1:
            m = [ch[0], ch[1], ch[2], ch[1]][i % 4] + (24 if lift else 12)
            place(out, pluck(f(m), .6), st + i * BAR / 8, .07 if i % 2 else .1)
        if lift and i % 2 == 0:
            place(out, kick(), st + i * BAR / 8, .5)
    k += 1; st = k * BAR
for m in (48, 55, 60, 64, 67):
    place(out, pad(f(m), 2.6), DUR - 2.6, .09)

# duck under the voice (fast attack, slow release)
raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "assets/vo_edit.wav", "-ac", "1", "-ar", str(SR),
                      "-f", "f32le", "-"], capture_output=True, check=True).stdout
v = np.abs(np.frombuffer(raw, np.float32)); v = np.pad(v, (0, max(0, N - len(v))))[:N]
hop = 441; blocks = v[: N // hop * hop].reshape(-1, hop).max(1)
env = np.zeros_like(blocks); e = 0.0
for i, b in enumerate(blocks):
    e = b if b > e else e * .94; env[i] = e
env = np.pad(np.repeat(env, hop), (0, N - len(blocks) * hop))
out *= 1 - .5 * np.clip(env / .2, 0, 1)
out[-int(SR * 1.2):] *= np.linspace(1, 0, int(SR * 1.2))
out *= 0.5 / np.abs(out).max()
pcm = (out * 32767).astype(np.int16).tobytes()
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                "assets/music_bed.wav"], input=pcm, check=True)
print("assets/music_bed.wav", DUR, "s")
