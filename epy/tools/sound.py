"""Sound design: synthesised 128-BPM beat + SFX, ducked under Epy's voice. No third-party audio.
python3 tools/sound.py VOICE.mp3 OUT_DIR  ->  OUT_DIR/mix.wav (voice+music+sfx), OUT_DIR/visemes.json"""
import json, os, subprocess, sys
import numpy as np
from scipy.signal import lfilter, butter, sosfilt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timing import OFF, TOTAL, FPS, t

VOICE, OUTD = sys.argv[1], sys.argv[2]
SR = 44100
N = int(SR * TOTAL)
rng = np.random.default_rng(7)
tt = lambda d: np.arange(int(SR * d)) / SR

def place(buf, sig, t0, g=1.0):
    i = int(t0 * SR); j = min(len(buf), i + len(sig))
    if 0 <= i < len(buf): buf[i:j] += sig[:j - i] * g
def lp(x, fc, order=2):  return sosfilt(butter(order, fc, "low", fs=SR, output="sos"), x)
def hp(x, fc, order=2):  return sosfilt(butter(order, fc, "high", fs=SR, output="sos"), x)
def bp(x, lo, hi):       return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)
def nf(m): return 440 * 2 ** ((m - 69) / 12)
def norm(x): return x / (np.abs(x).max() + 1e-9)

# ---------------- voice
raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", VOICE, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                     capture_output=True, check=True).stdout
v = np.frombuffer(raw, np.float32).astype(np.float64)
voice = np.zeros(N); place(voice, v, OFF)

# ---------------- drums / instruments
def kick():
    x = tt(0.42); f = 45 + 110 * np.exp(-x * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 7) + 0.25 * np.exp(-x * 300) * rng.standard_normal(len(x))
def clap():
    x = tt(0.3); n = bp(rng.standard_normal(len(x)), 900, 5000)
    env = sum(np.exp(-np.clip(x - d, 0, None) * 60) * (x >= d) for d in (0, 0.011, 0.023)) + np.exp(-x * 14) * 0.6
    return norm(n * env)
def hat(d=0.06):
    x = tt(d); return norm(hp(rng.standard_normal(len(x)), 7000)) * np.exp(-x * 70)
def saw(f, d):
    x = tt(d); ph = (f * x) % 1.0; return 2 * ph - 1
def bass(m, d):
    x = tt(d); s = saw(nf(m), d) + 0.5 * np.sin(2 * np.pi * nf(m - 12) * x)
    return lp(s, 420) * np.minimum(1, x * 200) * np.exp(-x * 2.5)
def pluck(m, d=0.28):
    x = tt(d); s = saw(nf(m), d) + saw(nf(m) * 1.006, d)
    return lp(s, 2600) * np.exp(-x * 11) * np.minimum(1, x * 400)
def pad(ms, d):
    x = tt(d); s = sum(saw(nf(m), d) + saw(nf(m) * 1.004, d) for m in ms)
    return lp(s, 1200) * np.minimum(1, x * 3) * np.minimum(1, (d - x) * 4) / len(ms)

BPM = 128; B = 60 / BPM
music = np.zeros(N); drums = np.zeros(N)
chords = [(57, [69, 72, 76]), (53, [65, 69, 72]), (48, [67, 72, 76]), (55, [67, 71, 74])]   # Am F C G
START = OFF + 0.0
K, C, H = kick(), clap(), hat()
nbeats = int((TOTAL - START) / B) + 1
tick_zone = (t("Tapi"), t("Mesej"))                 # breakdown: drums drop, clock ticks
for b in range(nbeats):
    tb = START + b * B
    bar = b // 4
    root, tri = chords[bar % 4]
    breakdown = tick_zone[0] - 0.05 <= tb < tick_zone[1] - 0.05
    if not breakdown:
        place(drums, K, tb, 0.9)
        if b % 2 == 1: place(drums, C, tb, 0.35)
        place(drums, hat(), tb + B / 2, 0.22)
        place(drums, hat(0.03), tb + B / 4 * 3, 0.10)
        place(music, bass(root - 12, B * 0.95), tb + B / 2, 0.42)
    if b % 4 == 0:
        place(music, pad(tri, 4 * B), tb, 0.16 if not breakdown else 0.22)
    for k in range(2):  # 8th-note arp
        m = tri[(b * 2 + k) % 3] + (12 if (b * 2 + k) % 6 >= 3 else 0)
        place(music, pluck(m), tb + k * B / 2, 0.10 if not breakdown else 0.06)

# ---------------- SFX
def whoosh(d=0.5, up=True):
    x = tt(d); sh = np.sin(np.pi * x / d) ** 2
    n = rng.standard_normal(len(x)); out = np.zeros_like(n)
    for i, (a, c) in enumerate([(0, 600), (0.33, 1800), (0.66, 4500)]):
        seg = bp(n, c * 0.5, c * 1.6); w = np.exp(-((x / d - (a if up else 1 - a)) / 0.3) ** 2); out += seg * w
    return norm(out) * sh
def impact(d=1.4):
    x = tt(d); f = 38 + 70 * np.exp(-x * 9)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 3.2)
    crack = lp(rng.standard_normal(len(x)), 3500) * np.exp(-x * 22)
    return norm(boom + 0.5 * crack)
def riser(d):
    x = tt(d); f = 200 * (12 ** (x / d))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + hp(rng.standard_normal(len(x)), 2000) * (x / d) * 0.6
    return s * (x / d) ** 2
def pop(m=84):
    x = tt(0.14); f = nf(m) * (1 + 1.2 * np.exp(-x * 60))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 30)
def ching():
    x = tt(1.2); s = sum(np.sin(2 * np.pi * f * x) * np.exp(-x * dk) for f, dk in [(2093, 4), (2637, 5), (3136, 6), (4186, 7)])
    bell = norm(s) * np.minimum(1, x * 2000)
    x2 = tt(0.12); clunk = lp(rng.standard_normal(len(x2)), 1500) * np.exp(-x2 * 40)
    out = bell.copy(); out[:len(clunk)] += clunk * 0.6; return out
def tick(hi=True):
    x = tt(0.05); return np.sin(2 * np.pi * (2400 if hi else 1800) * x) * np.exp(-x * 120)
def blip(m):
    x = tt(0.07); return np.sign(np.sin(2 * np.pi * nf(m) * x)) * np.exp(-x * 45) * 0.5
def siren(d):
    x = tt(d); f = 700 + 250 * np.sin(2 * np.pi * 3 * x)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, (d - x) * 6) * np.minimum(1, x * 30)

sfx = np.zeros(N)
place(sfx, impact(), 0.0, 0.9); place(sfx, siren(1.4), 0.05, 0.10)
place(sfx, whoosh(0.45), t("Semua") - 0.2, 0.35)
place(sfx, riser(1.0), t("RM20") - 1.0, 0.30)
place(sfx, impact(), t("RM20"), 0.85); place(sfx, ching(), t("RM20") + 0.05, 0.40)
items = [t("Massage"), t("aircon"), t("penapis", 1), t("penapis", 2), t("outdoor"), t("set"), t("peti"), t("washer")]
for i, ti in enumerate(items):
    place(sfx, pop(79 + [0, 2, 4, 5, 7, 9, 11, 12][i]), ti, 0.35); place(sfx, whoosh(0.3), ti - 0.12, 0.14)
place(sfx, whoosh(0.6, up=False), t("Ya") - 0.3, 0.35)
place(sfx, impact(), t("RM20", 2), 0.9); place(sfx, ching(), t("RM20", 2) + 0.03, 0.5)
place(sfx, impact(1.0), t("Tapi"), 0.55)
k = 0
x0 = t("Tapi") + 0.15
while x0 < t("Mesej") - 0.1:
    place(sfx, tick(k % 2 == 0), x0, 0.35); x0 += B / 2; k += 1
place(sfx, riser(0.9), t("Mesej") - 0.9, 0.25)
place(sfx, impact(1.0), t("Mesej"), 0.6); place(sfx, pop(88), t("@epyxcoway"), 0.35)
# one blip per spoken digit (digit times from a second Whisper pass, voice time)
for i, dt in enumerate([20.30, 20.68, 20.84, 21.22, 21.62, 21.82, 22.22, 22.74, 23.02, 23.38, 23.68]):
    place(sfx, blip(84 + (i % 4) * 2), dt + OFF, 0.22)
place(sfx, whoosh(0.5), t("Sebelum") - 0.3, 0.35)
place(sfx, impact(), t("terlambat"), 0.95); place(sfx, ching(), t("terlambat") + 0.1, 0.35)

# ---------------- mix: duck music under voice
env = np.sqrt(lfilter([1 - 0.9995], [1, -0.9995], voice ** 2))
duck = 1 - 0.45 * np.clip(env / (env.max() * 0.35), 0, 1)
duck = lfilter([1 - 0.9997], [1, -0.9997], duck)
bed = (music + drums) * duck
fade = np.ones(N); fe = int(1.2 * SR); fade[-fe:] = np.linspace(1, 0, fe)
mix = voice * 1.0 + bed * 0.55 + sfx * 0.55
mix *= fade
mix = np.tanh(mix * 1.1) / np.tanh(1.1)
mix /= np.abs(mix).max() / 0.95
def wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    import wave
    w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm); w.close()
wav(f"{OUTD}/_mix_raw.wav", mix)
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f"{OUTD}/_mix_raw.wav", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-ar", "48000", "-ac", "2", f"{OUTD}/mix.wav"], check=True)
os.remove(f"{OUTD}/_mix_raw.wav")

# ---------------- visemes: per video frame, 0 closed .. 3 wide, from voice loudness
nfr = int(TOTAL * FPS)
hop = SR // FPS
rms = np.array([np.sqrt(np.mean(voice[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(nfr)])
ref = np.percentile(rms[rms > rms.max() * 0.05], 90)
lvl = rms / ref
vis = np.select([lvl < 0.12, lvl < 0.35, lvl < 0.7], [0, 1, 2], 3)
# avoid single-frame flicker: a frame equal to neither neighbour takes the previous value
for i in range(1, nfr - 1):
    if vis[i] != vis[i - 1] and vis[i] != vis[i + 1]: vis[i] = vis[i - 1]
lvl_s = np.clip(lfilter([0.35], [1, -0.65], lvl), 0, 1.5)
json.dump({"fps": FPS, "visemes": vis.tolist(), "level": [round(float(x), 3) for x in lvl_s]}, open(f"{OUTD}/visemes.json", "w"))
print("ok", nfr, np.bincount(vis))
