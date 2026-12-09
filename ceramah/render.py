#!/usr/bin/env python3
"""Render the "Buat Baik" ceramah motion-graphics video (1080x1920, 30 fps), frame by frame,
synced to the word timings of the talk in assets/ceramah-buat-baik.mp3.

    python3 ceramah/render.py                      # full render -> output/_ceramah_video.mp4
    python3 ceramah/render.py --still 29.3 a.png   # one frame, for checking
"""
import json
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
import skia
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
AUDIO = os.path.join(REPO, "assets", "ceramah-buat-baik.mp3")
W, H, FPS = 1080, 1920, 30
DUR = 56.0
NFRAMES = int(round(DUR * FPS))
CX = W / 2
BPM = 92.0
BEAT = 60.0 / BPM


# ------------------------------------------------------------------ colours
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def col(h, a=1.0):
    r, g, b = hx(h) if isinstance(h, str) else h
    return skia.ColorSetARGB(int(255 * max(0, min(1, a))), int(r), int(g), int(b))


def mix(c1, c2, f):
    a, b = hx(c1) if isinstance(c1, str) else c1, hx(c2) if isinstance(c2, str) else c2
    return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


GOLD, CREAM, WHITE, INK = "#FFC93C", "#FFF4D6", "#FFFFFF", "#061A1F"
RED, PINK, TEAL, EMER = "#FF4D5A", "#FF6B8B", "#19D3C5", "#2BD99A"
GREY, BLUE, SKY = "#8C96A6", "#5B7CFA", "#7FC8FF"


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, t0, d):
    return clamp((t - t0) / d) if d > 0 else float(t >= t0)


def eo(x):
    return 1 - (1 - x) ** 3


def eio(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eob(x, s=1.9):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def pop(t, t0, d=0.38):
    return eob(prog(t, t0, d)) if t >= t0 else 0.0


def decay(t, t0, k=8.0):
    return math.exp(-(t - t0) * k) if t >= t0 else 0.0


def lerp(a, b, f):
    return a + (b - a) * f


def fade(t, t0, t1=None, d=0.18):
    """Visibility: fades in from t0, out at t1."""
    a = eo(prog(t, t0, d))
    if t1 is not None:
        a *= 1 - prog(t, t1, d)
    return a


# ------------------------------------------------------------------ fonts
FONT_DIR = os.path.join(REPO, "video", "fonts")
FONT_FILES = {"anton": "Anton-Regular.ttf", "black": "Poppins-Black.ttf",
              "xb": "Poppins-ExtraBold.ttf", "bold": "Poppins-Bold.ttf"}
TF = {k: skia.Typeface.MakeFromFile(os.path.join(FONT_DIR, v)) for k, v in FONT_FILES.items()}
_fc = {}


def font(name, size):
    key = (name, round(size, 1))
    if key not in _fc:
        f = skia.Font(TF[name], key[1])
        f.setEdging(skia.Font.Edging.kAntiAlias)
        f.setSubpixel(True)
        _fc[key] = f
    return _fc[key]


_rng = np.random.default_rng(11)
GRAIN = []
for _ in range(6):
    n = _rng.integers(0, 256, (H // 2, W // 2), dtype=np.uint8)
    GRAIN.append(skia.Image.fromarray(np.stack([n, n, n, np.full_like(n, 255)], -1),
                                      colorType=skia.kRGBA_8888_ColorType))


# ------------------------------------------------------------------ audio envelope
def load_env():
    """Voice loudness per video frame, 0..1 (fast attack, slow release)."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", AUDIO, "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop = 16000 // FPS
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(a) else 0
                    for i in range(NFRAMES)])
    rms = rms / (np.percentile(rms[rms > 0], 95) + 1e-9)
    out, v = np.zeros(NFRAMES), 0.0
    for i, x in enumerate(np.clip(rms, 0, 1.2)):
        v = x if x > v else v * 0.8 + x * 0.2
        out[i] = v
    return np.clip(out, 0, 1)


ENV = load_env()


def env(t):
    return float(ENV[min(NFRAMES - 1, max(0, int(t * FPS)))])


def beat(t):
    """Pulse on each music beat (1 at the hit, decaying)."""
    if t < MUSIC_START:
        return 0.0
    ph = ((t - MUSIC_START) % BEAT) / BEAT
    return math.exp(-ph * 7)


MUSIC_START = 0.0

# ------------------------------------------------------------------ captions
WORDS = json.load(open(os.path.join(HERE, "captions.json")))


def build_chunks(words):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        if (nxt is None or w.get("br") or len(cur) >= 4 or nxt["s"] - w["e"] > 0.35
                or len(txt) + len(nxt["w"]) > 19):
            chunks.append(cur)
            cur = []
    out = []
    for i, ch in enumerate(chunks):
        s, e = ch[0]["s"] - 0.05, ch[-1]["e"] + 0.4
        if i + 1 < len(chunks):
            nx = chunks[i + 1][0]["s"]
            if nx - ch[-1]["e"] < 0.8:
                e = max(min(e, nx - 0.05), ch[-1]["e"])
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)
CAP_Y = 1470


def clean(w):
    return w.strip(".,?!").upper()


def draw_captions(c, t):
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        size, gap = 66, 22
        f = font("black", size)
        widths = [f.measureText(clean(w["w"])) for w in ch]
        act = [w["s"] - 0.03 <= t < w["e"] + 0.02 for w in ch]
        if any(act):  # only one word highlighted at a time: the latest one started
            last = max(i for i, a in enumerate(act) if a)
            act = [i == last for i in range(len(ch))]
        scs = [1.0 + 0.16 * eob(prog(t, w["s"] - 0.03, 0.16)) if a else 1.0 for w, a in zip(ch, act)]
        total = sum(wd * sc for wd, sc in zip(widths, scs)) + gap * (len(ch) - 1)
        k = min(1.0, 960 / total)
        a_in, a_out = eo(prog(t, s, 0.1)), 1 - prog(t, e - 0.08, 0.08)
        y = CAP_Y + (1 - a_in) * 26
        c.save()
        c.translate(CX, y)
        c.scale(k, k)
        c.translate(-CX, -y)
        x = CX - total / 2
        for w, wd, sc, active in zip(ch, widths, scs, act):
            spoken = t >= w["s"] - 0.03
            if active:  # highlight block behind the word being spoken
                bw, bh = wd * sc + 26, size * 1.22
                rrect(c, x - 13, y - bh / 2 - 4, bw, bh, 14, P(GOLD, 0.95 * a_in * a_out))
            colr = INK if active else (WHITE if spoken else "#C9D6DA")
            text(c, clean(w["w"]), x + wd * sc / 2, y, size, colr, "black",
                 stroke=0 if active else 12, shadow=0 if active else 1,
                 alpha=a_in * a_out * (1 if spoken else 0.8), scale=sc)
            x += wd * sc + gap
        c.restore()


# ------------------------------------------------------------------ primitives
def P(colr, a=1.0, stroke=0, cap=True, blur=0):
    p = skia.Paint(AntiAlias=True, Color=col(colr, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap:
            p.setStrokeCap(skia.Paint.kRound_Cap)
            p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def text(c, s, x, y, size, colr=WHITE, fnt="anton", stroke=0, stroke_col=INK, shadow=0.0,
         alpha=1.0, scale=1.0, rot=0.0, glow=None, align="c"):
    if alpha <= 0.004 or scale <= 0.002:
        return 0
    f = font(fnt, size)
    w = f.measureText(s)
    m = f.getMetrics()
    base = -(m.fAscent + m.fDescent) / 2
    ox = -w / 2 if align == "c" else (0 if align == "l" else -w)
    c.save()
    c.translate(x, y)
    if rot:
        c.rotate(rot)
    c.scale(scale, scale)
    if glow:
        c.drawString(s, ox, base, f, P(glow, 0.75 * alpha, blur=size * 0.22))
    if shadow:
        c.drawString(s, ox, base + size * 0.08, f, P("#000000", 0.55 * shadow * alpha, blur=size * 0.1))
    if stroke:
        c.drawString(s, ox, base, f, P(stroke_col, alpha, stroke=stroke))
    c.drawString(s, ox, base, f, P(colr, alpha))
    c.restore()
    return w * scale


def tw(s, size, fnt="anton"):
    return font(fnt, size).measureText(s)


def slam(c, s, x, y, size, t, t0, colr=WHITE, t1=None, fnt="anton", glow=None, rot=0.0,
         stroke=10, maxw=980):
    """Big word that slams in from a large scale with a ghost trail; fades out at t1."""
    if t < t0 or (t1 is not None and t > t1 + 0.2):
        return
    k = prog(t, t0, 0.3)
    sc = lerp(2.3, 1.0, eob(k, 1.4))
    fit = min(1.0, maxw / max(1, tw(s, size, fnt)))
    a = eo(prog(t, t0, 0.1))
    if t1 is not None:
        o = prog(t, t1, 0.2)
        a *= 1 - o
        sc *= 1 + 0.25 * eo(o)
    for j in (3, 2, 1):
        if k < 1:
            text(c, s, x, y, size * fit, colr, fnt, alpha=a * 0.18 * (1 - k), scale=sc * (1 + 0.18 * j * (1 - k)),
                 rot=rot)
    text(c, s, x, y, size * fit, colr, fnt, stroke=stroke, shadow=1, alpha=a, scale=sc, rot=rot, glow=glow)


def word_build(c, items, t, y, size, colr=WHITE, fnt="anton", gap=None, t1=None, hi=None, maxw=980):
    """A line built word by word: items = [(word, time), ...]; hi = {word_index: colour}."""
    gap = size * 0.25 if gap is None else gap
    ws = [tw(w, size, fnt) for w, _ in items]
    total = sum(ws) + gap * (len(ws) - 1)
    k = min(1.0, maxw / total)
    x = CX - total * k / 2
    out = 1.0 if t1 is None else 1 - prog(t, t1, 0.2)
    for i, ((w, ts), wd) in enumerate(zip(items, ws)):
        p = pop(t, ts, 0.32)
        if p > 0:
            cc = hi.get(i, colr) if hi else colr
            text(c, w, x + wd * k / 2, y + (1 - min(1, p)) * 40, size * k, cc, fnt, stroke=size * 0.06,
                 shadow=1, alpha=eo(prog(t, ts, 0.1)) * out, scale=p)
        x += (wd + gap) * k


def rrect(c, x, y, w, h, r, paint):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r), paint)


def soft_circle(c, x, y, r, colr, a):
    if a <= 0.003 or r <= 0:
        return
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(
        skia.Point(x, y), r, [col(colr, a), col(colr, a * 0.35), col(colr, 0)], [0, 0.45, 1]))
    c.drawCircle(x, y, r, p)


def partial(path, f):
    if f >= 1:
        return path
    pm = skia.PathMeasure(path, False)
    d = skia.Path()
    if f > 0:
        pm.getSegment(0, pm.getLength() * f, d, True)
    return d


def heart_path(cx, cy, s):
    p = skia.Path()
    for i in range(121):
        u = i / 120 * 2 * math.pi
        x = 16 * math.sin(u) ** 3
        y = 13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)
        px, py = cx + x * s / 17, cy - y * s / 17 - s * 0.12
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    return p


def heart(c, x, y, s, colr=PINK, alpha=1.0, crack=0.0, split=0.0, glow=0.0):
    """Heart of half-width ~s. crack 0..1 draws the crack, split pushes the halves apart."""
    if alpha <= 0.004 or s <= 0:
        return
    if glow > 0:
        soft_circle(c, x, y, s * 2.1, colr, 0.5 * glow * alpha)
    hp = heart_path(x, y, s)
    zig = skia.Path().moveTo(x, y - s * 0.62)
    pts = [(x + s * 0.12, y - s * 0.35), (x - s * 0.1, y - s * 0.08), (x + s * 0.14, y + s * 0.2),
           (x - s * 0.06, y + s * 0.45), (x, y + s * 0.88)]
    for px, py in pts:
        zig.lineTo(px, py)
    shade = mix(colr, "#000000", 0.25)
    if split > 0.001:
        for sg in (-1, 1):
            c.save()
            c.translate(sg * split * s * 0.22, split * s * 0.1)
            c.rotate(sg * split * 9)
            half = skia.Path(zig)
            half.lineTo(x + sg * s * 2, y + s * 2).lineTo(x + sg * s * 2, y - s * 2).close()
            c.clipPath(half, doAntiAlias=True)
            c.drawPath(hp, P(colr, alpha))
            c.drawPath(hp, P(shade, alpha * 0.5, stroke=s * 0.04))
            c.restore()
        return
    c.drawPath(hp, P(colr, alpha))
    hl = skia.Path().addArc(skia.Rect.MakeXYWH(x - s * 0.72, y - s * 0.78, s * 0.6, s * 0.6), 200, 70)
    c.drawPath(hl, P(WHITE, 0.55 * alpha, stroke=s * 0.07))
    if crack > 0:
        c.drawPath(partial(zig, crack), P("#3A0710", alpha, stroke=s * 0.07))


def check_path(x, y, s):
    return skia.Path().moveTo(x - 0.5 * s, y).lineTo(x - 0.12 * s, y + 0.38 * s).lineTo(x + 0.55 * s, y - 0.4 * s)


def sparkle(c, x, y, r, colr, a, rot=0):
    if a <= 0.01:
        return
    p = skia.Path()
    for i in range(8):
        ang = math.radians(rot + i * 45)
        rr = r if i % 2 == 0 else r * 0.22
        px, py = x + math.cos(ang) * rr, y + math.sin(ang) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    c.drawPath(p, P(colr, a))
    c.drawCircle(x, y, r * 0.5, P(colr, a * 0.4, blur=r * 0.4))


def rays(c, x, y, n, r, rot, colr, a, width=0.5):
    if a <= 0.005:
        return
    p = skia.Path()
    for i in range(n):
        a0 = math.radians(rot + i * 360 / n)
        a1 = a0 + width * 2 * math.pi / n
        p.moveTo(x, y)
        p.lineTo(x + math.cos(a0) * r, y + math.sin(a0) * r)
        p.lineTo(x + math.cos(a1) * r, y + math.sin(a1) * r)
        p.close()
    pt = skia.Paint(AntiAlias=True)
    pt.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r, [col(colr, a), col(colr, 0)]))
    c.drawPath(p, pt)


def burst(c, x, y, t, t0, colr=GOLD, n=14, r0=60, r1=300, seed=1):
    """Lines shooting outward from (x, y) at t0."""
    if t < t0 or t > t0 + 0.6:
        return
    k = eo(prog(t, t0, 0.55))
    rr = np.random.default_rng(seed)
    for i in range(n):
        ang = i / n * 2 * math.pi + rr.uniform(-0.15, 0.15)
        a0, a1 = r0 + (r1 - r0) * k * 0.55, r0 + (r1 - r0) * k
        c.drawLine(x + math.cos(ang) * a0, y + math.sin(ang) * a0, x + math.cos(ang) * a1,
                   y + math.sin(ang) * a1, P(colr, 1 - k, stroke=10 * (1 - k) + 2))


def confetti(c, t, t0, x=CX, y=700, n=40, seed=4, colors=(GOLD, PINK, TEAL, WHITE)):
    if t < t0 or t > t0 + 2.5:
        return
    rr = np.random.default_rng(seed)
    dt = t - t0
    for i in range(n):
        ang = rr.uniform(0, 2 * math.pi)
        sp = rr.uniform(500, 1100)
        px = x + math.cos(ang) * sp * dt * 0.8
        py = y + math.sin(ang) * sp * dt * 0.8 + 600 * dt * dt
        a = 1 - prog(t, t0 + 1.4, 1.0)
        c.save()
        c.translate(px, py)
        c.rotate(dt * rr.uniform(200, 700))
        rrect(c, -9, -5, 18, 10, 3, P(colors[i % len(colors)], a))
        c.restore()


def icon_person(c, x, y, s, colr, alpha=1.0, glow=0.0):
    """Head-and-shoulders icon; (x, y) is the middle of the shoulders."""
    if alpha <= 0.004 or s <= 0:
        return
    if glow > 0:
        soft_circle(c, x, y - 30 * s, 120 * s, colr, 0.6 * glow * alpha)
    c.drawCircle(x, y - 62 * s, 26 * s, P(colr, alpha))
    pth = skia.Path()
    pth.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - 44 * s, y - 28 * s, 88 * s, 74 * s), 40 * s, 40 * s))
    c.save()
    c.clipRect(skia.Rect.MakeXYWH(x - 52 * s, y - 30 * s, 104 * s, 58 * s))
    c.drawPath(pth, P(colr, alpha))
    c.restore()


def pill(c, label, x, y, size, bg, fg, a=1.0, s=1.0, fnt="black"):
    if a <= 0.004 or s <= 0:
        return
    w = tw(label, size, fnt) + size * 0.9
    h = size * 1.45
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rrect(c, -w / 2, -h / 2 + 5, w, h, h / 2, P("#000000", 0.35 * a, blur=6))
    rrect(c, -w / 2, -h / 2, w, h, h / 2, P(bg, a))
    text(c, label, 0, 0, size, fg, fnt, alpha=a)
    c.restore()


def stamp(c, label, x, y, size, t, t0, colr=RED, rot=-12, t1=None):
    if t < t0:
        return
    k = prog(t, t0, 0.22)
    sc = lerp(2.6, 1.0, eo(k))
    a = eo(prog(t, t0, 0.08)) * (1 if t1 is None else 1 - prog(t, t1, 0.2))
    w = tw(label, size) + size * 0.7
    h = size * 1.35
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(sc, sc)
    rrect(c, -w / 2, -h / 2, w, h, 14, P(colr, a * 0.12))
    rrect(c, -w / 2, -h / 2, w, h, 14, P(colr, a, stroke=size * 0.1, cap=False))
    rrect(c, -w / 2 + 12, -h / 2 + 12, w - 24, h - 24, 8, P(colr, a * 0.6, stroke=3, cap=False))
    text(c, label, 0, 0, size, colr, "anton", alpha=a)
    c.restore()


def coin(c, x, y, r, rot=0, alpha=1.0):
    c.save()
    c.translate(x, y)
    c.scale(max(0.15, abs(math.cos(rot))), 1)
    c.drawCircle(0, 0, r, P("#E09B1B", alpha))
    c.drawCircle(0, -r * 0.06, r * 0.9, P("#FFD04A", alpha))
    c.drawCircle(0, -r * 0.06, r * 0.7, P("#E8A92A", alpha, stroke=r * 0.07))
    text(c, "RM", 0, -r * 0.06, r * 0.62, "#A8670A", "black", alpha=alpha)
    c.restore()


def padlock(c, x, y, s, alpha=1.0, open_=0.0, colr=GOLD):
    sh = skia.Path().addArc(skia.Rect.MakeXYWH(x - 55 * s, y - 120 * s - open_ * 40 * s, 110 * s, 130 * s), 180, 180)
    sh.moveTo(x - 55 * s, y - 55 * s - open_ * 40 * s).lineTo(x - 55 * s, y - 10 * s)
    sh.moveTo(x + 55 * s, y - 55 * s - open_ * 40 * s).lineTo(x + 55 * s, y - 10 * s - open_ * 40 * s)
    c.drawPath(sh, P("#B8C2CC", alpha, stroke=22 * s, cap=False))
    rrect(c, x - 85 * s, y - 20 * s + 8 * s, 170 * s, 140 * s, 26 * s, P("#000000", 0.4 * alpha, blur=10))
    rrect(c, x - 85 * s, y - 20 * s, 170 * s, 140 * s, 26 * s, P(colr, alpha))
    rrect(c, x - 85 * s, y - 20 * s, 170 * s, 30 * s, 14 * s, P(WHITE, 0.25 * alpha))
    c.drawCircle(x, y + 38 * s, 18 * s, P(INK, alpha))
    rrect(c, x - 7 * s, y + 40 * s, 14 * s, 42 * s, 6 * s, P(INK, alpha))


def document(c, x, y, s, t, alpha=1.0, rot=0.0, title="HUTANG"):
    if alpha <= 0.004:
        return
    w, h = 440 * s, 560 * s
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    rrect(c, -w / 2, -h / 2 + 14, w, h, 28 * s, P("#000000", 0.45 * alpha, blur=22))
    rrect(c, -w / 2, -h / 2, w, h, 28 * s, P(CREAM, alpha))
    rrect(c, -w / 2, -h / 2, w, 130 * s, 28 * s, P("#E2B04A", alpha))
    c.drawRect(skia.Rect.MakeXYWH(-w / 2, -h / 2 + 100 * s, w, 30 * s), P("#E2B04A", alpha))
    text(c, title, 0, -h / 2 + 66 * s, 86 * s, INK, "anton", alpha=alpha)
    for i in range(5):
        yy = -h / 2 + 175 * s + i * 62 * s
        rrect(c, -w / 2 + 40 * s, yy, (w - 80 * s) * (0.55 + 0.3 * ((i * 37) % 5) / 5), 20 * s, 10 * s,
              P("#C9BFA6", alpha))
        if i < 3:
            text(c, ["RM500", "RM1,200", "RM800"][i], w / 2 - 50 * s, yy + 10 * s, 34 * s, "#7A5A1A", "black",
                 alpha=alpha, align="r")
    rrect(c, -w / 2 + 40 * s, h / 2 - 90 * s, w - 80 * s, 4 * s, 2, P("#7A5A1A", alpha))
    text(c, "JUMLAH", -w / 2 + 40 * s, h / 2 - 52 * s, 38 * s, "#7A5A1A", "black", alpha=alpha, align="l")
    text(c, "RM2,500", w / 2 - 40 * s, h / 2 - 52 * s, 42 * s, RED, "black", alpha=alpha, align="r")
    c.restore()


def chain(c, x0, y0, x1, y1, f, s=1.0, alpha=1.0, colr="#C9D1DA"):
    """Chain of links from (x0,y0) toward (x1,y1); f = 0..1 how much is drawn."""
    L = math.hypot(x1 - x0, y1 - y0)
    ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
    step = 52 * s
    n = int(L * f / step)
    c.save()
    c.translate(x0, y0)
    c.rotate(ang)
    for i in range(n):
        px = i * step + step / 2
        if i % 2 == 0:
            rrect(c, px - 36 * s, -20 * s, 72 * s, 40 * s, 20 * s, P("#000000", 0.35 * alpha, stroke=16 * s, blur=4))
            rrect(c, px - 36 * s, -20 * s, 72 * s, 40 * s, 20 * s, P(colr, alpha, stroke=12 * s))
        else:
            c.drawLine(px - 32 * s, 0, px + 32 * s, 0, P(mix(colr, "#000000", 0.25), alpha, stroke=14 * s))
    c.restore()


def bulb(c, x, y, s, on=1.0, alpha=1.0, flicker=0.0, t=0.0):
    lvl = on * (1 - flicker * (0.5 + 0.5 * math.sin(t * 47) * math.sin(t * 13)))
    if lvl > 0:
        soft_circle(c, x, y, 330 * s, GOLD, 0.6 * lvl * alpha)
        rays(c, x, y, 14, 420 * s, t * 20, GOLD, 0.3 * lvl * alpha, 0.35)
    glass = mix("#59636E", "#FFE89A", lvl)
    c.drawCircle(x, y, 130 * s, P(glass, alpha))
    neck = skia.Path().moveTo(x - 80 * s, y + 90 * s).lineTo(x - 62 * s, y + 175 * s).lineTo(x + 62 * s, y + 175 * s) \
        .lineTo(x + 80 * s, y + 90 * s).close()
    c.drawPath(neck, P(glass, alpha))
    for i in range(3):
        rrect(c, x - 66 * s, y + 178 * s + i * 30 * s, 132 * s, 24 * s, 12 * s, P("#9BA6B2", alpha))
    fil = skia.Path().moveTo(x - 40 * s, y + 100 * s).lineTo(x - 40 * s, y + 10 * s)
    for i in range(5):
        fil.lineTo(x - 40 * s + (i + 0.5) * 16 * s, y - 20 * s * (1 if i % 2 == 0 else -0.2))
    fil.lineTo(x + 40 * s, y + 10 * s).lineTo(x + 40 * s, y + 100 * s)
    c.drawPath(fil, P(mix("#3A4048", "#FF8A00", lvl), alpha, stroke=7 * s))
    hl = skia.Path().addArc(skia.Rect.MakeXYWH(x - 100 * s, y - 100 * s, 120 * s, 120 * s), 190, 70)
    c.drawPath(hl, P(WHITE, 0.6 * alpha, stroke=14 * s))


def cloud(c, x, y, s, colr="#6E7A90", alpha=1.0):
    for dx, dy, r in [(-80, 10, 60), (-20, -30, 80), (60, -5, 70), (110, 25, 50), (10, 30, 62)]:
        c.drawCircle(x + dx * s, y + dy * s, r * s, P(colr, alpha))


def rain(c, x, y, s, t, alpha=1.0):
    for i in range(9):
        ph = (t * 1.6 + i * 0.37) % 1.0
        px = x + (-100 + i * 25) * s
        py = y + ph * 260 * s
        c.drawLine(px, py, px - 8 * s, py + 34 * s, P(SKY, alpha * (1 - ph), stroke=6 * s))


def sun(c, x, y, s, t, alpha=1.0):
    rays(c, x, y, 12, 210 * s, t * 30, GOLD, 0.7 * alpha, 0.4)
    soft_circle(c, x, y, 190 * s, GOLD, 0.5 * alpha)
    c.drawCircle(x, y, 82 * s, P("#FFD54A", alpha))


def smiley(c, x, y, r, t, alpha=1.0, laugh=1.0):
    c.drawCircle(x, y + r * 0.06, r, P("#000000", 0.3 * alpha, blur=r * 0.1))
    c.drawCircle(x, y, r, P("#FFD54A", alpha))
    for sg in (-1, 1):
        arc = skia.Path().addArc(skia.Rect.MakeXYWH(x + sg * r * 0.38 - r * 0.17, y - r * 0.32, r * 0.34, r * 0.3),
                                 200, 140)
        c.drawPath(arc, P("#4A2A00", alpha, stroke=r * 0.08))
        c.drawCircle(x + sg * r * 0.6, y + r * 0.18, r * 0.14, P(PINK, 0.5 * alpha, blur=r * 0.05))
    m = skia.Path()
    m.moveTo(x - r * 0.5, y + r * 0.12)
    m.quadTo(x, y + r * (0.75 + 0.1 * laugh), x + r * 0.5, y + r * 0.12)
    m.close()
    c.drawPath(m, P("#6B1E12", alpha))
    c.save()
    c.clipPath(m, doAntiAlias=True)
    c.drawCircle(x, y + r * 0.72, r * 0.3, P("#FF7A7A", alpha))
    c.restore()


def mihrab(c, x, top, w, bottom, alpha, glow=0.0):
    p = skia.Path().moveTo(x - w / 2, bottom).lineTo(x - w / 2, top + w * 0.55)
    p.quadTo(x - w / 2, top + w * 0.12, x, top)
    p.quadTo(x + w / 2, top + w * 0.12, x + w / 2, top + w * 0.55)
    p.lineTo(x + w / 2, bottom)
    if glow > 0:
        fill = skia.Path(p)
        fill.close()
        pt = skia.Paint(AntiAlias=True)
        pt.setShader(skia.GradientShader.MakeLinear([skia.Point(0, top), skia.Point(0, bottom)],
                                                    [col("#FFF1B8", 0.85 * glow * alpha), col(GOLD, 0.1 * alpha)]))
        c.drawPath(fill, pt)
    c.drawPath(p, P(GOLD, 0.6 * alpha, stroke=26, blur=14))
    c.drawPath(p, P(GOLD, alpha, stroke=10))


def crescent(c, x, y, r, alpha=1.0, colr=GOLD):
    a = skia.Path().addCircle(x, y, r)
    b = skia.Path().addCircle(x + r * 0.42, y - r * 0.2, r * 0.86)
    d = skia.Op(a, b, skia.PathOp.kDifference_PathOp)
    c.drawPath(d, P(colr, 0.5 * alpha, blur=r * 0.25))
    c.drawPath(d, P(colr, alpha))


def globe(c, x, y, r, t, grey=0.0, alpha=1.0):
    sea = mix("#1E7BD8", "#4A5260", grey)
    land = mix("#3BD47A", "#6F7782", grey)
    soft_circle(c, x, y, r * 1.6, mix(SKY, GREY, grey), 0.35 * alpha)
    c.drawCircle(x, y, r, P(sea, alpha))
    c.save()
    c.clipPath(skia.Path().addCircle(x, y, r), doAntiAlias=True)
    rot = t * 0.5
    for lon, lat, rr in [(0.2, -0.35, 0.34), (0.7, 0.1, 0.26), (1.9, -0.2, 0.4), (2.4, 0.4, 0.22), (3.4, 0.05, 0.36),
                         (4.4, -0.45, 0.25), (5.2, 0.3, 0.3)]:
        ang = lon + rot
        if math.cos(ang) < -0.1:
            continue
        px = x + r * math.sin(ang) * math.cos(lat)
        py = y + r * math.sin(lat)
        c.save()
        c.translate(px, py)
        c.scale(max(0.2, math.cos(ang)), 1)
        c.drawCircle(0, 0, r * rr, P(land, alpha))
        c.drawCircle(r * rr * 0.6, r * rr * 0.4, r * rr * 0.7, P(land, alpha))
        c.restore()
    for k in range(6):
        ph = (k / 6 * math.pi + rot) % math.pi
        ew = abs(math.cos(ph)) * r
        c.drawOval(skia.Rect.MakeXYWH(x - ew, y - r, ew * 2, r * 2), P(WHITE, 0.16 * alpha, stroke=3))
    for k in (-0.5, 0, 0.5):
        yy = y + k * r
        hw = math.sqrt(max(0, r * r - (k * r) ** 2))
        c.drawOval(skia.Rect.MakeXYWH(x - hw, yy - hw * 0.1, hw * 2, hw * 0.2), P(WHITE, 0.16 * alpha, stroke=3))
    c.restore()
    c.drawCircle(x - r * 0.35, y - r * 0.4, r * 0.5, P(WHITE, 0.14 * alpha, blur=r * 0.2))
    c.drawCircle(x, y, r, P(WHITE, 0.4 * alpha, stroke=5))


def arrow(c, x0, y0, x1, y1, bend, f, colr, alpha, width=14, dash=False):
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2 + bend
    p = skia.Path().moveTo(x0, y0).quadTo(mx, my, x1, y1)
    seg = partial(p, f)
    pt = P(colr, alpha, stroke=width)
    if dash:
        pt.setPathEffect(skia.DashPathEffect.Make([30, 22], 0))
    c.drawPath(seg, pt)
    if f > 0.97:
        ang = math.atan2(y1 - my, x1 - mx)
        for da in (2.6, -2.6):
            c.drawLine(x1, y1, x1 + math.cos(ang + da) * 46, y1 + math.sin(ang + da) * 46, P(colr, alpha, stroke=width))


def cross(c, x, y, s, t, t0, colr=RED):
    if t < t0:
        return
    k = pop(t, t0, 0.3)
    c.drawCircle(x, y, 62 * s * k, P(colr))
    for sg in (-1, 1):
        c.drawLine(x - 26 * s * k, y - 26 * sg * s * k, x + 26 * s * k, y + 26 * sg * s * k, P(WHITE, stroke=13 * s))


def check(c, x, y, s, t, t0, colr=EMER):
    if t < t0:
        return
    k = pop(t, t0, 0.3)
    c.drawCircle(x, y, 62 * s * k, P(colr))
    c.drawPath(partial(check_path(x, y, 52 * s), eo(prog(t, t0 + 0.08, 0.25))), P(WHITE, stroke=13 * s))


# ------------------------------------------------------------------ background
PALETTE = [  # time, top, bottom, glow
    (0.0, "#06303A", "#010D12", "#19D3C5"),
    (6.3, "#2D0F1C", "#0B0307", "#FF4D6D"),
    (10.0, "#06303A", "#010D12", "#2BD99A"),
    (12.7, "#141B36", "#03050E", "#7FA7FF"),
    (17.2, "#2E0C10", "#0C0304", "#FF4D5A"),
    (23.4, "#2E2208", "#0B0802", "#FFC93C"),
    (30.2, "#1C1030", "#06030C", "#A77BFF"),
    (35.3, "#06303A", "#010D12", "#19D3C5"),
    (39.2, "#2E2208", "#0B0802", "#FFC93C"),
    (40.75, "#053A2C", "#01110C", "#2BD99A"),
    (46.5, "#1D1F26", "#07080A", "#9AA4B5"),
    (48.1, "#141B36", "#03050E", "#7FA7FF"),
    (52.8, "#2E2208", "#0B0802", "#FFC93C"),
]


def palette(t):
    cur = [hx(x) for x in PALETTE[0][1:]]
    for k in PALETTE[1:]:
        if t >= k[0]:
            f = eio(prog(t, k[0], 0.6))
            cur = [mix(cur[i], k[1 + i], f) for i in range(3)]
    return cur


def _star_pattern():
    """8-point star lattice (two squares rotated 45 deg), the classic Islamic tile."""
    p = skia.Path()
    step, r = 216, 74
    for gy in range(-1, H // step + 3):
        for gx in range(-1, W // step + 2):
            cx = gx * step + (step / 2 if gy % 2 else 0)
            cy = gy * step
            for rot in (0, 45):
                for i in range(4):
                    a = math.radians(rot + 45 + i * 90)
                    x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
                    p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
                p.close()
            p.addCircle(cx, cy, r * 0.32)
    return p


STARS = _star_pattern()
PARTS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(5, 28), _rng.uniform(0.05, 0.2),
          _rng.uniform(15, 60), _rng.uniform(0, 6.28)) for _ in range(36)]


def draw_bg(c, t):
    top, bot, glow = palette(t)
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    e, b = env(t), beat(t)
    c.save()
    c.translate(0, -(t * 18) % 432)
    c.drawPath(STARS, P(glow, 0.06 + 0.05 * b + 0.04 * e, stroke=2.4))
    c.restore()
    soft_circle(c, CX, 760, 780 + 150 * e + 60 * b, glow, 0.2 + 0.25 * e + 0.08 * b)
    for x, y, r, a, sp, ph in PARTS:
        yy = (y - t * sp) % (H + 100) - 50
        xx = x + math.sin(t * 0.6 + ph) * 34
        soft_circle(c, xx, yy, r * (1 + 0.5 * e), glow, a * (0.7 + 0.6 * e))


def draw_overlay(c, t, frame):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.45), H * 0.72,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.6)],
                                               [0, 0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    g = skia.Paint()
    g.setAlphaf(0.07)
    g.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(GRAIN[frame % len(GRAIN)], skia.Rect.MakeWH(W, H), skia.SamplingOptions(), g)
    for tf, amt, colr in FLASHES:
        a = amt * decay(t, tf, 12)
        if a > 0.01:
            c.drawRect(skia.Rect.MakeWH(W, H), P(colr, a))
    if t > DUR - 0.8:
        c.drawRect(skia.Rect.MakeWH(W, H), P("#000000", eio(prog(t, DUR - 0.8, 0.7))))


FLASHES = [(0.55, 0.5, WHITE), (6.42, 0.45, RED), (7.2, 0.3, WHITE), (17.73, 0.4, WHITE), (22.6, 0.6, RED),
           (29.0, 0.65, "#FFF1B8"), (34.31, 0.4, WHITE), (45.5, 0.45, WHITE), (52.9, 0.55, "#FFF1B8")]
IMPACTS = [(0.55, 24), (1.85, 18), (4.03, 14), (6.42, 26), (7.2, 20), (9.0, 12), (12.41, 8), (13.96, 12),
           (17.73, 24), (18.78, 10), (21.88, 10), (22.6, 36), (27.6, 10), (29.0, 30), (32.36, 18), (34.31, 26),
           (36.18, 9), (37.89, 9), (38.7, 14), (39.49, 12), (45.5, 20), (46.9, 10), (49.11, 12), (51.12, 12),
           (52.9, 26)]


def camera(t):
    dx = dy = z = 0.0
    for ti, amp in IMPACTS:
        if t >= ti:
            k = math.exp(-(t - ti) * 9)
            dx += amp * k * math.sin((t - ti) * 73)
            dy += amp * k * math.cos((t - ti) * 57)
            z += 0.045 * (amp / 25) * math.exp(-(t - ti) * 6)
    z += 0.012 * env(t) + 0.006 * beat(t)
    return dx, dy, 1 + z


# ------------------------------------------------------------------ scenes
def s_hook(c, t):  # 0 - 2.45  "Kalau kita buat baik kepada orang, orang tak balas budi."
    word_build(c, [("KALAU", 0.0), ("KITA", 0.39)], t, 390, 100, WHITE)
    slam(c, "BUAT BAIK", CX, 590, 250, t, 0.55, GOLD, glow=GOLD)
    burst(c, CX, 590, t, 0.55, GOLD, 18, 200, 620)
    hx_, hy = 330, 960
    s = 130 * pop(t, 0.76, 0.4) * (1 + 0.06 * env(t))
    heart(c, hx_, hy, s, PINK, glow=0.6)
    icon_person(c, 760, 990, 1.5 * pop(t, 1.22, 0.35), TEAL)
    if t >= 1.07:
        arrow(c, hx_ + 120, hy - 90, 700, 900, -150, eo(prog(t, 1.07, 0.4)), GOLD, 1.0)
        for i in range(3):  # little hearts travelling along
            ph = ((t - 1.07) * 1.2 + i / 3) % 1
            if t > 1.3:
                qx = lerp(hx_ + 120, 700, ph)
                qy = lerp(hy - 90, 900, ph) - 150 * 4 * ph * (1 - ph) * 0.5
                heart(c, qx, qy, 22, PINK, alpha=0.9)
    if t >= 1.6:
        arrow(c, 700, 1080, hx_ + 100, 1060, 110, eo(prog(t, 1.6, 0.3)), GREY, 0.9, dash=True)
    cross(c, CX - 20, 1135, 1.0, t, 1.85)
    slam(c, "TAK BALAS BUDI", CX, 1280, 140, t, 1.85, RED, stroke=12)


def s_beri(c, t):  # 2.45 - 7.15  "Kita buat baik kepada orang, orang tak payah... sakit hati."
    hy = 800
    grey = eo(prog(t, 4.85, 0.6))
    pts = [(210, 480, 2.5), (CX, 360, 3.22), (870, 480, 3.6)]
    for i, (px, py, t0) in enumerate(pts):
        cc = mix(TEAL, GREY, grey)
        icon_person(c, px, py, 1.25 * pop(t, t0, 0.35), cc)
        if t > t0 + 0.2 and t < 6.42:
            for j in range(2):
                ph = ((t - t0) * 0.9 + j / 2 + i * 0.13) % 1
                qx, qy = lerp(CX, px, ph), lerp(hy - 60, py + 40, ph)
                heart(c, qx, qy, 26 * (1 - 0.4 * ph), PINK, alpha=(1 - ph) * (1 - grey * 0.6))
    for i, (px, py, t0) in enumerate(pts):  # returning arrows that never arrive
        if t > 4.03:
            k = eo(prog(t, 4.03 + i * 0.08, 0.35))
            mx, my = lerp(px, CX, 0.45 * k), lerp(py + 50, hy - 140, 0.45 * k)
            c.drawLine(px, py + 50, mx, my, P(GREY, 0.7, stroke=8))
            if k >= 1:
                cross(c, mx, my, 0.55, t, 4.45 + i * 0.08)
    crack = eo(prog(t, 6.42, 0.18))
    split = eo(prog(t, 6.6, 0.3)) * 0.8
    colr = mix(PINK, "#B0233B", crack)
    heart(c, CX, hy, 190 * pop(t, 2.5, 0.45) * (1 + 0.07 * env(t) * (1 - crack)), colr, crack=crack, split=split,
          glow=0.6 * (1 - crack))
    slam(c, "TAK PAYAH", CX, 1200, 190, t, 4.03, WHITE, t1=6.3)
    slam(c, "SAKIT HATI", CX, 1200, 200, t, 6.42, RED, glow=RED)


def s_tamak(c, t):  # 7.15 - 10.0  "Tak nak buat baik kat orang... dia orang miskin."
    word_build(c, [("TAK", 7.2), ("NAK", 7.43), ("BUAT", 7.56), ("BAIK", 7.73)], t, 330, 140, WHITE,
               hi={0: RED, 1: RED})
    mv = eio(prog(t, 8.9, 0.5))
    x = lerp(CX, 320, mv)
    s = lerp(1.0, 0.72, mv)
    heart(c, x, 770, 190 * s * pop(t, 7.2, 0.3), "#8C2A3E", glow=0.2)
    for i in range(4):  # coins locked inside
        coin(c, x - 70 * s + i * 46 * s, 760 - (i % 2) * 40 * s, 34 * s, t * 3 + i, alpha=pop(t, 7.3 + i * 0.07, 0.3))
    drop = eo(prog(t, 7.2, 0.25))
    padlock(c, x, lerp(400, 820, drop) + 0, 1.15 * s, alpha=drop)
    if t >= 9.0:
        a = eo(prog(t, 9.0, 0.3))
        icon_person(c, 780, 840, 1.9 * pop(t, 9.0, 0.35), "#9AA4B5")
        bowl = skia.Path().addArc(skia.Rect.MakeXYWH(700, 860, 160, 110), 0, 180)
        c.drawPath(bowl, P("#C9B79A", a))
        rrect(c, 700, 905, 160, 12, 6, P("#A8977C", a))
        pill(c, "MISKIN", 780, 1030, 52, "#4A5260", WHITE, a, pop(t, 9.47, 0.3))
    slam(c, "DIA ORANG MISKIN", CX, 1220, 130, t, 9.0, WHITE)


def s_sembuh(c, t):  # 10.0 - 12.7  "Buat baik, tak payah sakit hati kita."
    heal = eio(prog(t, 10.1, 0.8))
    colr = mix("#B0233B", PINK, heal)
    s = 190 * (1 + 0.08 * env(t)) * (1 + 0.12 * decay(t, 10.9, 6))
    heart(c, CX, 760, s, colr, crack=1 - heal if heal < 1 else 0, split=0.8 * (1 - heal), glow=heal)
    if heal >= 1:
        rays(c, CX, 760, 16, 520, t * 25, PINK, 0.25, 0.4)
        for i in range(6):
            ang = t * 1.4 + i * 1.047
            sparkle(c, CX + math.cos(ang) * 300, 760 + math.sin(ang) * 260, 26, WHITE, 0.8, t * 90)
    slam(c, "BUAT BAIK", CX, 360, 170, t, 10.07, GOLD, glow=GOLD)
    slam(c, "TAK PAYAH", CX, 1120, 130, t, 10.85, WHITE)
    if t >= 11.8:
        a = eo(prog(t, 11.8, 0.15))
        text(c, "SAKIT HATI", CX, 1260, 130, RED, stroke=10, shadow=1, alpha=a, scale=pop(t, 11.8, 0.3))
        wdt = tw("SAKIT HATI", 130) + 40
        f = eo(prog(t, 12.2, 0.2))
        c.drawLine(CX - wdt / 2, 1262, CX - wdt / 2 + wdt * f, 1262, P(WHITE, a, stroke=16))
    check(c, CX + 210, 600, 1.1, t, 12.41)


def s_seumur(c, t):  # 12.7 - 17.2  "Tapi ada ke hati kita sakit-sakit seumur? Dan dia orang tu seronok seumur."
    word_build(c, [("TAPI", 12.8), ("ADA", 13.1), ("KE?", 13.39)], t, 300, 120, WHITE)
    # left card: us, rain
    lk = eo(prog(t, 12.85, 0.45))
    lx = lerp(-300, 290, lk)
    rrect(c, lx - 230, 430, 460, 640, 46, P("#1B2748", 0.95 * lk))
    rrect(c, lx - 230, 430, 460, 640, 46, P(SKY, 0.35 * lk, stroke=4))
    pill(c, "KITA", lx, 430, 50, SKY, INK, lk)
    sad = eo(prog(t, 13.96, 0.4))
    heart(c, lx, 830, 120 * (1 + 0.05 * math.sin(t * 9) * sad), mix(PINK, "#7A2840", sad), crack=sad, alpha=lk)
    if t > 13.96:
        cloud(c, lx - 15, 600, 1.0 * pop(t, 13.96, 0.35), "#596481", lk)
        rain(c, lx - 10, 640, 1.0, t, lk * sad)
    slam(c, "SAKIT-SAKIT", lx, 1140, 84, t, 13.96, "#FF8FA0", stroke=8, maxw=440)
    # right card: him, sunshine
    rk = eo(prog(t, 15.4, 0.45))
    if rk > 0:
        rx = lerp(W + 300, 790, rk)
        rrect(c, rx - 230, 430, 460, 640, 46, P("#4A3410", 0.95 * rk))
        rrect(c, rx - 230, 430, 460, 640, 46, P(GOLD, 0.4 * rk, stroke=4))
        c.save()
        c.clipRect(skia.Rect.MakeXYWH(rx - 230, 430, 460, 640))
        sun(c, rx + 90, 560, 0.8, t, rk)
        c.restore()
        pill(c, "DIA", rx, 430, 50, GOLD, INK, rk)
        bob = math.sin(t * 12) * 10 * eo(prog(t, 16.24, 0.2))
        smiley(c, rx, 850 + bob, 125 * pop(t, 15.7, 0.4), t, rk)
        slam(c, "SERONOK!", rx, 1140, 92, t, 16.24, GOLD, stroke=8, maxw=440, glow=GOLD)
    if t >= 14.52:
        pill(c, "SEUMUR HIDUP?", CX, 1290, 54, WHITE, INK, eo(prog(t, 14.52, 0.2)), pop(t, 14.52, 0.3))


def s_hutang(c, t):  # 17.2 - 23.4  "Dia tak bayar hutang... Cerdik bagi dia. Adakah cerdik gitu? Kita ni bodoh gitu? Tak!"
    out = 1 - eo(prog(t, 22.6, 0.12))  # everything is knocked away by "TAK!"
    mv = eio(prog(t, 18.6, 0.5))
    dx, dy = lerp(CX, 280, mv), lerp(720, 600, mv)
    ds = lerp(1.0, 0.62, mv) * pop(t, 17.3, 0.4)
    c.save()
    c.translate(dx, dy)
    c.scale(ds, ds)
    c.translate(-dx, -dy)
    document(c, dx, dy, 1.0, t, out, rot=-4)
    stamp(c, "TAK BAYAR", dx, dy + 40, 96, t, 17.73, RED, -14)
    c.restore()
    if t >= 18.6 and out > 0:
        on = eo(prog(t, 18.78, 0.2))
        flick = clamp((t - 20.3) / 0.2) if t < 21.3 else 1.0
        bulb(c, 770, 600, 0.9 * pop(t, 18.7, 0.4), on * (1 - 0.85 * eo(prog(t, 21.34, 0.3))), out,
             flicker=flick * 0.9 if t > 20.3 else 0, t=t)
        pill(c, '"CERDIK"', 770, 380, 50, GOLD, INK, out * on, pop(t, 18.78, 0.3))
    if out > 0:
        slam(c, "CERDIK?", CX, 1200, 200, t, 20.32, GOLD, t1=21.25)
        slam(c, "KITA BODOH?", CX, 1200, 170, t, 21.34, "#B9C4D6", t1=22.5)
    if t >= 22.6:
        rays(c, CX, 760, 18, 900, t * 30, RED, 0.35 * fade(t, 22.6), 0.45)
        burst(c, CX, 760, t, 22.6, RED, 20, 260, 760, seed=3)
        slam(c, "TAK!", CX, 760, 480, t, 22.6, RED, glow=RED, stroke=16)


def s_akhirat(c, t):  # 23.4 - 30.2  "...buat baik kepada orang, tak payah pun, boleh balik akhirat kelak. Janji Tuhan."
    gl = eo(prog(t, 27.83, 0.5))
    jt = prog(t, 29.0, 0.4)
    mihrab(c, CX, 160, 400, 560, eo(prog(t, 23.6, 0.6)) * (1 - 0.6 * jt), glow=0.25 + 0.75 * gl)
    crescent(c, CX, 330, 60 * pop(t, 24.0, 0.5), 1 - jt * 0.5)
    px, py = CX, 1200
    others = eo(prog(t, 25.45, 0.5))
    for sx in (-1, 1):
        icon_person(c, CX + sx * 300, 1210, 1.3 * pop(t, 25.1, 0.35), mix(TEAL, GREY, others), alpha=1 - 0.3 * others)
        if others > 0.5:
            cross(c, CX + sx * 300 + 50, 1090, 0.5, t, 25.6)
    icon_person(c, px, py, 1.7 * pop(t, 23.6, 0.4), GOLD, glow=0.3 + 0.7 * gl)
    # good deeds rise to the mihrab ...
    if 26.0 <= t < 28.4:
        for i in range(12):
            ph = ((t - 26.0) * 0.8 + i / 12) % 1
            if t - 26.0 < ph / 0.8:
                continue
            x = px + math.sin(i * 2.3 + ph * 6) * 120 * (1 - ph)
            y = lerp(py - 140, 560, ph)
            a = (1 - ph) * (1 - prog(t, 28.0, 0.4))
            if i % 2:
                heart(c, x, y, 26, PINK, a)
            else:
                sparkle(c, x, y, 30, GOLD, a, t * 120 + i * 30)
    # ... and come back as a beam of light
    if t >= 27.83:
        bw = 260 * eo(prog(t, 27.83, 0.3)) * (1 - 0.5 * jt)
        pt = skia.Paint(AntiAlias=True)
        pt.setShader(skia.GradientShader.MakeLinear([skia.Point(CX - bw / 2, 0), skia.Point(CX + bw / 2, 0)],
                                                    [col(GOLD, 0), col("#FFF1B8", 0.55), col(GOLD, 0)]))
        c.drawRect(skia.Rect.MakeLTRB(CX - bw / 2, 560, CX + bw / 2, 1260), pt)
        for i in range(10):
            ph = ((t - 27.83) * 1.3 + i / 10) % 1
            sparkle(c, CX + math.sin(i * 3.1) * bw * 0.35, lerp(580, 1150, ph), 18, WHITE, (1 - ph) * (1 - jt * 0.7))
    slam(c, "BUAT BAIK", CX, 700, 150, t, 26.0, WHITE, t1=27.5)
    slam(c, "BOLEH BALIK", CX, 690, 160, t, 27.6, WHITE, t1=28.9)
    slam(c, "DI AKHIRAT", CX, 860, 120, t, 28.26, GOLD, t1=28.9)
    if t >= 29.0:
        rays(c, CX, 820, 20, 1000, t * 18, GOLD, 0.45 * fade(t, 29.0), 0.4)
        burst(c, CX, 820, t, 29.0, "#FFF1B8", 22, 200, 800, seed=8)
        slam(c, "JANJI", CX, 720, 230, t, 29.0, WHITE, glow=GOLD, stroke=12)
        slam(c, "TUHAN", CX, 940, 260, t, 29.49, GOLD, glow=GOLD, stroke=12)


def s_sangkut(c, t):  # 30.2 - 35.3  "Dan mana-mana orang ... tak bayar hutang kita, dia akan tersangkut ... di akhirat kelak."
    sp = eo(prog(t, 30.45, 0.5))
    document(c, CX, 720, 1.05 * pop(t, 30.45, 0.45), t, 1.0, rot=(1 - sp) * 40 + 3 * math.sin(t * 1.5))
    stamp(c, "TAK BAYAR", CX, 760, 100, t, 32.36, RED, -12)
    f1, f2 = eo(prog(t, 33.71, 0.45)), eo(prog(t, 33.85, 0.45))
    if t >= 33.71:
        shake = 5 * decay(t, 34.31, 6) * math.sin(t * 60)
        chain(c, 60, 360 + shake, 1020, 1080 + shake, f1, 1.1)
        chain(c, 1020, 360 - shake, 60, 1080 - shake, f2, 1.1)
        k = eo(prog(t, 34.31, 0.2))
        if k > 0:
            padlock(c, CX, 690 + (1 - k) * -300, 1.3, k, colr="#9AA4B5")
    word_build(c, [("TAK", 32.2), ("BAYAR", 32.36), ("HUTANG", 32.58)], t, 1220, 130, WHITE, t1=33.6,
               hi={2: GOLD})
    slam(c, "TERSANGKUT!", CX, 1220, 170, t, 33.71, "#C9A8FF", glow="#A77BFF")
    if t >= 34.63:
        pill(c, "DI AKHIRAT KELAK", CX, 330, 56, "#A77BFF", WHITE, eo(prog(t, 34.63, 0.2)), pop(t, 34.63, 0.3))


def s_untung(c, t):  # 35.3 - 39.2  "Jadi, apa susah kita dan apa untung pada dia?"
    slam(c, "JADI...", CX, 340, 150, t, 35.38, WHITE)
    for (x, t0, label, sub, colr, icon) in [(290, 36.18, "SUSAH", "KITA?", SKY, "heart"),
                                            (790, 37.89, "UNTUNG", "DIA?", GOLD, "coin")]:
        k = pop(t, t0 - 0.12, 0.4)
        if k <= 0:
            continue
        fl = eo(prog(t, t0 - 0.12, 0.35))
        c.save()
        c.translate(x, 800)
        c.scale(max(0.02, abs(math.cos((1 - fl) * math.pi / 2))) * k, k)
        rrect(c, -220, -300 + 12, 440, 600, 40, P("#000000", 0.4, blur=16))
        rrect(c, -220, -300, 440, 600, 40, P("#0F2B33"))
        rrect(c, -220, -300, 440, 600, 40, P(colr, 0.8, stroke=5))
        if icon == "heart":
            heart(c, 0, -110, 95, PINK, glow=0.4)
        else:
            for i in range(3):
                coin(c, -60 + i * 60, -110 + (i % 2) * -30, 58, t * 4 + i)
        text(c, label, 0, 80, 110, colr, "anton", stroke=8, shadow=1)
        text(c, sub, 0, 195, 90, WHITE, "anton", stroke=8, shadow=1)
        c.restore()
    stamp(c, "TIADA", 290, 1180, 84, t, 38.7, EMER, -8)
    stamp(c, "TIADA", 790, 1180, 84, t, 38.85, EMER, 8)


def s_fikir(c, t):  # 39.2 - 40.75  "Fikir begitu, insyaAllah."
    bulb(c, CX, 640, 1.15 * pop(t, 39.25, 0.4), eo(prog(t, 39.49, 0.15)), 1.0, t=t)
    slam(c, "FIKIR BEGITU", CX, 1110, 160, t, 39.49, GOLD, glow=GOLD)
    if t >= 40.27:
        text(c, "InsyaAllah", CX, 1260, 96, WHITE, "xb", stroke=8, shadow=1, alpha=eo(prog(t, 40.27, 0.2)),
             scale=pop(t, 40.27, 0.35))


RING = [  # angle, label, colour, time
    (-150, "CINA", "#FF6B6B", 42.5), (-30, "MELAYU", TEAL, 43.34), (150, "ORANG PUTIH", "#7FA7FF", 44.1),
    (30, "SEMUA", "#FFB547", 44.75), (-90, "", "#C38BFF", 44.85), (90, "", "#FF8FC8", 44.95),
]


def s_dunia(c, t):  # 40.75 - 48.1  "Kalau tiap orang fikir begitu, Cina baik, Melayu baik, ... dunia aman damai. Tapi..."
    gx, gy, R = CX, 760, 360
    grey = eo(prog(t, 46.57, 0.6))
    peace = eo(prog(t, 45.5, 0.4)) * (1 - grey)
    word_build(c, [("KALAU", 40.83), ("TIAP", 41.08), ("ORANG", 41.43), ("FIKIR", 41.66), ("BEGITU", 42.13)],
               t, 250, 84, WHITE, t1=45.4)
    if peace > 0:
        rays(c, gx, gy, 18, 760, t * 15, EMER, 0.35 * peace, 0.4)
    globe(c, gx, gy, 210 * pop(t, 40.83, 0.5) * (1 + 0.03 * env(t)), t, grey)
    # ring of people holding hands
    pos = []
    for ang, label, colr, t0 in RING:
        if t < t0:
            continue
        drift = grey * 60
        a = math.radians(ang + t * 6 * (1 - grey))
        x = gx + math.cos(a) * (R + drift)
        y = gy + math.sin(a) * (R + drift)
        pos.append((x, y, t0))
    if peace > 0 and len(pos) == len(RING):
        order = sorted(pos, key=lambda p: math.atan2(p[1] - gy, p[0] - gx))
        rp = skia.Path()
        for i, (x, y, _) in enumerate(order + order[:1]):
            rp.moveTo(x, y) if i == 0 else rp.lineTo(x, y)
        c.drawPath(partial(rp, peace), P(GOLD, 0.5, stroke=22, blur=10))
        c.drawPath(partial(rp, peace), P(GOLD, 0.95, stroke=8))
    for (ang, label, colr, t0), (x, y, _) in zip(RING, pos):
        cc = mix(colr, "#5C6370", grey)
        s = 0.95 * pop(t, t0, 0.35)
        c.drawCircle(x, y - 20, 78 * s, P("#071A1F", 0.85))
        c.drawCircle(x, y - 20, 78 * s, P(cc, 0.9, stroke=5))
        icon_person(c, x, y + 10, 0.95 * s, cc, glow=0.5 * peace)
    for (ang, label, colr, t0), (x, y, _) in zip(RING, pos):
        cc = mix(colr, "#5C6370", grey)
        if label:
            pill(c, label + " BAIK", x, y + 92, 36, cc, INK,
                 1 - grey, pop(t, t0 + 0.4, 0.3))
    if peace > 0:
        for i in range(8):
            ang = t * 0.9 + i * 0.785
            heart(c, gx + math.cos(ang) * 250, gy + math.sin(ang) * 250, 20, PINK, peace * 0.9)
    confetti(c, t, 45.5, gx, gy, 50, seed=6)
    slam(c, "DUNIA AMAN DAMAI", CX, 1270, 140, t, 45.5, GOLD, t1=46.5, glow=GOLD)
    slam(c, "APA BOLEH BUAT?", CX, 1270, 140, t, 46.9, "#C9D1DA")


def s_jahil(c, t):  # 48.1 - 52.8  "Manusia ada yang jahil, ada yang pandai. Yang jahil lebih banyak daripada yang pandai."
    cols, rows = 6, 5
    rr = np.random.default_rng(21)
    order = rr.permutation(cols * rows)
    smart = set(order[:7].tolist())
    shrink = eio(prog(t, 50.75, 0.5))
    sx, sy, sc = lerp(CX, CX, shrink), lerp(700, 560, shrink), lerp(1.0, 0.72, shrink)
    for i in range(cols * rows):
        r, cidx = divmod(i, cols)
        x = sx + (cidx - (cols - 1) / 2) * 150 * sc
        y = sy + (r - (rows - 1) / 2) * 150 * sc + 40
        t0 = 48.23 + (r + cidx) * 0.035
        k = pop(t, t0, 0.3)
        if i in smart:
            g = eo(prog(t, 50.07 + (i % 7) * 0.03, 0.25))
            colr = mix(WHITE, GOLD, g)
            icon_person(c, x, y, 0.95 * sc * k, colr, glow=0.8 * g)
            if g > 0.5:
                sparkle(c, x + 40 * sc, y - 100 * sc, 14 * sc, WHITE, g, t * 140 + i * 20)
        else:
            gr = eo(prog(t, 49.11 + (i % 11) * 0.02, 0.25))
            icon_person(c, x, y, 0.95 * sc * k, mix(WHITE, "#5C6370", gr), alpha=1 - 0.35 * gr)
    if t < 50.8:
        pill(c, "JAHIL", 300, 270, 56, "#5C6370", WHITE, eo(prog(t, 49.11, 0.2)), pop(t, 49.11, 0.3))
        pill(c, "PANDAI", 780, 270, 56, GOLD, INK, eo(prog(t, 50.07, 0.2)), pop(t, 50.07, 0.3))
    # bar comparison
    if t >= 50.8:
        base = 1300
        a = eo(prog(t, 50.8, 0.3))
        for (bx, label, colr, hgt, t0, fg) in [(380, "JAHIL", "#6B7484", 400, 51.12, WHITE),
                                                (700, "PANDAI", GOLD, 120, 52.26, INK)]:
            h = hgt * eo(prog(t, t0, 0.6))
            rrect(c, bx - 110, base - h, 220, h + 6, 22, P(colr, a))
            rrect(c, bx - 110, base - h, 220, 26, 13, P(WHITE, 0.25 * a))
            pill(c, label, bx, base + 50, 46, colr, fg, a)
            if h > 60:
                text(c, f"{int(round(23 if label == 'JAHIL' else 7) * h / hgt)}", bx, base - h + 60, 70, fg, "anton",
                     alpha=a)
        if t >= 51.59:
            k = pop(t, 51.59, 0.35)
            text(c, "LEBIH", 720, base - 330, 72, WHITE, "anton", stroke=8, shadow=1, scale=k, rot=-6)
            text(c, "BANYAK", 720, base - 250, 80, RED, "anton", stroke=8, shadow=1, scale=k, rot=-6)


def s_akhir(c, t):  # 52.8 - end  outro
    rays(c, CX, 700, 20, 1100, t * 14, GOLD, 0.4 * fade(t, 52.9), 0.4)
    heart(c, CX, 760, 260 * pop(t, 52.85, 0.5) * (1 + 0.05 * beat(t)), PINK, alpha=0.35, glow=0.7)
    crescent(c, CX + 250, 330, 56 * pop(t, 53.2, 0.5))
    sparkle(c, CX + 330, 290, 22, GOLD, eo(prog(t, 53.4, 0.3)), t * 60)
    slam(c, "BUAT BAIK", CX, 640, 250, t, 52.9, GOLD, glow=GOLD, stroke=12)
    if t >= 53.4:
        text(c, "BIAR ALLAH", CX, 870, 120, WHITE, "anton", stroke=10, shadow=1, alpha=eo(prog(t, 53.4, 0.2)),
             scale=pop(t, 53.4, 0.35))
        text(c, "YANG BALAS", CX, 1000, 120, WHITE, "anton", stroke=10, shadow=1, alpha=eo(prog(t, 53.7, 0.2)),
             scale=pop(t, 53.7, 0.35))
    if t >= 54.3:
        pill(c, "Kongsikan jika bermanfaat", CX, 1250, 46, WHITE, INK, eo(prog(t, 54.3, 0.25)),
             pop(t, 54.3, 0.35), "xb")
    confetti(c, t, 52.9, CX, 640, 60, seed=9, colors=(GOLD, WHITE, PINK))


SCENES = [
    (0.0, 2.45, s_hook), (2.45, 7.15, s_beri), (7.15, 10.0, s_tamak), (10.0, 12.7, s_sembuh),
    (12.7, 17.2, s_seumur), (17.2, 23.4, s_hutang), (23.4, 30.2, s_akhirat), (30.2, 35.3, s_sangkut),
    (35.3, 39.2, s_untung), (39.2, 40.75, s_fikir), (40.75, 48.1, s_dunia), (48.1, 52.8, s_jahil),
    (52.8, DUR + 1, s_akhir),
]
XF = 0.25  # cross-fade


def draw_frame(c, frame):
    t = frame / FPS
    draw_bg(c, t)
    dx, dy, z = camera(t)
    c.save()
    c.translate(CX + dx, H * 0.42 + dy)
    c.scale(z, z)
    c.translate(-CX, -H * 0.42)
    for t0, t1, fn in SCENES:
        if not (t0 <= t < t1 + XF):
            continue
        a_in = eo(prog(t, t0, XF)) if t0 > 0 else 1.0
        a_out = 1 - eo(prog(t, t1, XF))
        a = a_in * a_out
        if a <= 0.004:
            continue
        sc = 1 + 0.06 * (1 - a_in) - 0.05 * (1 - a_out)
        c.save()
        c.translate(CX, H * 0.4)
        c.scale(sc, sc)
        c.translate(-CX, -H * 0.4)
        if a < 0.999:
            c.saveLayerAlpha(None, int(a * 255))
        fn(c, t)
        if a < 0.999:
            c.restore()
        c.restore()
    c.restore()
    draw_captions(c, t)
    draw_overlay(c, t, frame)


def render_range(args):
    start, end, path = args
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    ff = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
         "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in range(start, end):
        c.clear(skia.ColorBLACK)
        draw_frame(c, f)
        surf.flushAndSubmit()
        ff.stdin.write(buf.tobytes())
    ff.stdin.close()
    ff.wait()
    return path


def still(t, path):
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    draw_frame(c, int(round(t * FPS)))
    surf.flushAndSubmit()
    Image.fromarray(buf[..., :3].copy()).save(path)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        for i in range(2, len(sys.argv) - 1, 2):
            still(float(sys.argv[i]), sys.argv[i + 1])
        return
    out_dir = os.path.join(REPO, "output")
    tmp = os.path.join(out_dir, "_parts_ceramah")
    os.makedirs(tmp, exist_ok=True)
    n = os.cpu_count() or 4
    per = math.ceil(NFRAMES / (n * 3))
    jobs = [(s, min(NFRAMES, s + per), os.path.join(tmp, f"p{i:03d}.mp4"))
            for i, s in enumerate(range(0, NFRAMES, per))]
    with Pool(n) as pool:
        for i, _ in enumerate(pool.imap(render_range, jobs)):
            print(f"  part {i + 1}/{len(jobs)} done", flush=True)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as fh:
        fh.writelines(f"file '{j[2]}'\n" for j in jobs)
    out = os.path.join(out_dir, "_ceramah_video.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out],
                   check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", out)


if __name__ == "__main__":
    main()
