#!/usr/bin/env python3
"""Render the Coway massage-chair story video (1080x1920, 30 fps), frame by frame,
synced to the voiceover's word timings.

    python3 video/render.py                      # full render -> output/_video_only.mp4
    python3 video/render.py --still 28.9 a.png   # one frame, for checking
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
W, H, FPS = 1080, 1920, 30
DUR = 60.0
NFRAMES = int(round(DUR * FPS))
CX = W / 2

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


YELLOW, TEAL, RED, WHITE = "#FFD23F", "#19D3C5", "#FF4D5A", "#FFFFFF"
GOLD, INK, SKIN, PINK = "#FFB547", "#0B1D26", "#F2C49B", "#FF6B8B"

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


# ------------------------------------------------------------------ assets
FONT_FILES = {
    "anton": "Anton-Regular.ttf",
    "black": "Poppins-Black.ttf",
    "xb": "Poppins-ExtraBold.ttf",
    "bold": "Poppins-Bold.ttf",
}
TF = {k: skia.Typeface.MakeFromFile(os.path.join(HERE, "fonts", v)) for k, v in FONT_FILES.items()}
_fc = {}


def font(name, size):
    key = (name, round(size, 1))
    if key not in _fc:
        f = skia.Font(TF[name], key[1])
        f.setEdging(skia.Font.Edging.kAntiAlias)
        f.setSubpixel(True)
        _fc[key] = f
    return _fc[key]


SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
_chair = np.asarray(Image.open(os.path.join(HERE, "chair_cutout.png")).convert("RGBA")).copy()
CHAIR = skia.Image.fromarray(_chair, colorType=skia.kRGBA_8888_ColorType)
_grey = _chair.copy()
_g = (_grey[..., :3].astype(np.float32) @ np.array([0.3, 0.59, 0.11]))[..., None]
_grey[..., :3] = np.clip(_g * 0.55, 0, 255).astype(np.uint8)
CHAIR_DIM = skia.Image.fromarray(_grey, colorType=skia.kRGBA_8888_ColorType)

_rng = np.random.default_rng(7)
GRAIN = []
for _ in range(6):
    n = _rng.integers(0, 256, (H // 2, W // 2), dtype=np.uint8)
    g = np.stack([n, n, n, np.full_like(n, 255)], -1)
    GRAIN.append(skia.Image.fromarray(g, colorType=skia.kRGBA_8888_ColorType))


def load_env():
    """Voice loudness per video frame, 0..1."""
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", os.path.join(REPO, "assets", "voiceover.mp3"),
         "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop = 16000 // FPS
    n = NFRAMES
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(a) else 0 for i in range(n)])
    rms = rms / (np.percentile(rms[rms > 0], 95) + 1e-9)
    out = np.zeros(n)
    v = 0.0
    for i, x in enumerate(np.clip(rms, 0, 1.2)):
        v = x if x > v else v * 0.82 + x * 0.18
        out[i] = v
    return np.clip(out, 0, 1)


ENV = load_env()


def env(t):
    return float(ENV[min(NFRAMES - 1, max(0, int(t * FPS)))])


# ------------------------------------------------------------------ captions
WORDS = json.load(open(os.path.join(HERE, "captions.json")))


def build_chunks(words):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        brk = (nxt is None or w.get("br") or len(cur) >= 3 or w["w"][-1] in ".,?" or nxt["s"] - w["e"] > 0.3
               or len(txt) + len(nxt["w"]) > 17)
        if brk:
            chunks.append(cur)
            cur = []
    out = []
    for i, ch in enumerate(chunks):
        s = ch[0]["s"] - 0.06
        e = ch[-1]["e"] + 0.45
        if i + 1 < len(chunks):
            e = min(e, chunks[i + 1][0]["s"] - 0.06) if chunks[i + 1][0]["s"] - ch[-1]["e"] < 0.8 else e
            e = max(e, ch[-1]["e"])
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)
CAPTION_END = 49.55  # from here the CTA graphics carry the words


def clean(w):
    return w.strip(".,?").upper()


def draw_captions(c, t):
    if t >= CAPTION_END:
        return
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        size = 74
        f = font("black", size)
        gap = 24
        widths = [f.measureText(clean(w["w"])) for w in ch]
        act = [w["s"] - 0.03 <= t < w["e"] + 0.02 for w in ch]
        scs = [1.0 + 0.14 * eob(prog(t, w["s"] - 0.03, 0.18)) if a else 1.0 for w, a in zip(ch, act)]
        total = sum(wd * sc for wd, sc in zip(widths, scs)) + gap * (len(ch) - 1)
        k = min(1.0, 940 / total)
        a_in = eo(prog(t, s, 0.12))
        a_out = 1 - prog(t, e - 0.1, 0.1)
        y = 1370 + (1 - a_in) * 30
        bk = k * (0.9 + 0.1 * eob(prog(t, s, 0.25)))
        c.save()
        c.translate(CX, y)
        c.scale(bk, bk)
        c.translate(-CX, -y)
        x = CX - total / 2
        for w, wd, sc, active in zip(ch, widths, scs, act):
            spoken = t >= w["s"] - 0.03
            colr = YELLOW if active else (WHITE if spoken else "#BFD3DA")
            text(c, clean(w["w"]), x + wd * sc / 2, y, size, colr, "black", stroke=13, shadow=1,
                 alpha=a_in * a_out * (1 if spoken else 0.75), scale=sc)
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
        c.drawString(s, ox, base, f, P(glow, 0.8 * alpha, blur=size * 0.22))
    if shadow:
        c.drawString(s, ox, base + size * 0.08, f, P("#000000", 0.5 * shadow * alpha, blur=size * 0.1))
    if stroke:
        c.drawString(s, ox, base, f, P(stroke_col, alpha, stroke=stroke))
    c.drawString(s, ox, base, f, P(colr, alpha))
    c.restore()
    return w * scale


def tw(s, size, fnt="anton"):
    return font(fnt, size).measureText(s)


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


def draw_chair(c, x, y, h, alpha=1.0, glow=None, glow_a=0.6, dim=False, rot=0):
    if alpha <= 0.004 or h <= 1:
        return
    s = h / CHAIR.height()
    w = CHAIR.width() * s
    if glow:
        soft_circle(c, x, y, h * 0.75, glow, glow_a * alpha)
    c.drawOval(skia.Rect.MakeXYWH(x - w * 0.42, y + h * 0.43, w * 0.84, h * 0.1), P("#000000", 0.45 * alpha, blur=18))
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(alpha)
    c.drawImageRect(CHAIR_DIM if dim else CHAIR, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), SAMP, p)
    c.restore()


def person(c, x, y, s, body="#3FA7D6", hair="#1A1A1A", old=False, walk=None, alpha=1.0, bow=0.0, female=False):
    """Flat figure; (x, y) is the ground point, ~380*s tall."""
    if alpha <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    layer = alpha < 0.999
    if layer:
        c.saveLayerAlpha(None, int(alpha * 255))
    leg = P("#24303A", stroke=30)
    sw = math.sin(walk) * 0.42 if walk is not None else 0
    for sg in (-1, 1):
        a = sw * sg
        c.drawLine(sg * 15, -150, sg * 15 + math.sin(a) * 140, -12 + (1 - math.cos(a)) * -10, leg)
    hunch = 14 if old else 0
    c.save()
    c.rotate(hunch * 0.6)
    arm = P(body, stroke=26)
    for sg in (-1, 1):
        a = -sw * sg
        c.drawLine(sg * 44, -270, sg * 52 + math.sin(a) * 60, -170, arm)
    rrect(c, -50, -300, 100, 170, 42, P(body))
    hx_, hy = hunch * 0.9, -352 + bow * 14
    c.save()
    c.translate(hx_, hy)
    c.rotate(bow * 18)
    c.drawCircle(0, 0, 48, P(SKIN))
    if old:
        hp = skia.Path().addArc(skia.Rect.MakeXYWH(-50, -50, 100, 100), 190, 160)
        c.drawPath(hp, P("#E3E3E3", stroke=14, cap=True))
        c.drawCircle(-46, -4, 12, P("#E3E3E3"))
        c.drawCircle(46, -4, 12, P("#E3E3E3"))
        c.drawLine(-14, 22, 14, 22, P("#E3E3E3", stroke=8))
    elif female:
        c.drawCircle(0, -14, 50, P(hair))
        c.drawCircle(0, -62, 22, P(hair))
        c.drawCircle(0, 8, 42, P(SKIN))
    else:
        hp = skia.Path().addArc(skia.Rect.MakeXYWH(-50, -52, 100, 96), 180, 180)
        c.drawPath(hp, P(hair))
        rrect(c, -50, -12, 100, 12, 0, P(SKIN, 0))
    c.restore()
    if old:
        c.drawLine(62, -175, 82, 0, P("#8B5A2B", stroke=10))
    c.restore()
    if layer:
        c.restore()
    c.restore()


def icon_person(c, x, y, s, colr, alpha=1.0):
    c.drawCircle(x, y - 62 * s, 24 * s, P(colr, alpha))
    pth = skia.Path()
    pth.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - 42 * s, y - 30 * s, 84 * s, 70 * s), 38 * s, 38 * s))
    c.save()
    c.clipRect(skia.Rect.MakeXYWH(x - 50 * s, y - 32 * s, 100 * s, 54 * s))
    c.drawPath(pth, P(colr, alpha))
    c.restore()


def face(c, cx, cy, r, old, closed, smile, tears, t, sad=0.0):
    c.drawCircle(cx, cy + r * 0.06, r * 1.04, P("#000000", 0.35, blur=r * 0.12))
    for sg in (-1, 1):
        c.drawCircle(cx + sg * r * 0.95, cy + r * 0.05, r * 0.17, P("#E4AE84"))
    c.drawCircle(cx, cy, r, P(SKIN))
    if old:
        for sg in (-1, 1):
            c.drawCircle(cx + sg * r * 0.82, cy - r * 0.38, r * 0.24, P("#E6E6E6"))
        hp = skia.Path().addArc(skia.Rect.MakeXYWH(cx - r * 0.9, cy - r * 1.02, r * 1.8, r * 1.2), 200, 140)
        c.drawPath(hp, P("#E6E6E6", stroke=r * 0.08))
    else:
        hp = skia.Path()
        hp.moveTo(cx - r * 1.0, cy - r * 0.05)
        hp.cubicTo(cx - r * 1.05, cy - r * 1.25, cx + r * 1.05, cy - r * 1.25, cx + r * 1.0, cy - r * 0.05)
        hp.cubicTo(cx + r * 0.85, cy - r * 0.55, cx + r * 0.2, cy - r * 0.62, cx - r * 0.3, cy - r * 0.5)
        hp.cubicTo(cx - r * 0.7, cy - r * 0.45, cx - r * 0.9, cy - r * 0.3, cx - r * 1.0, cy - r * 0.05)
        c.drawPath(hp, P("#1C1C1C"))
    ey = cy - r * 0.05
    brow = P("#9A9A9A" if old else "#1C1C1C", stroke=r * 0.06)
    for sg in (-1, 1):
        ex = cx + sg * r * 0.36
        lift = sad * r * 0.1
        c.drawLine(ex - r * 0.16, ey - r * 0.3 + (lift if sg < 0 else -lift) * sg * -1,
                   ex + r * 0.16, ey - r * 0.3 - (lift if sg < 0 else -lift) * sg * -1, brow)
        if closed < 0.5:
            c.drawCircle(ex, ey, r * 0.075 * (1 - closed * 1.6), P("#2A1A12"))
            c.drawCircle(ex + r * 0.025, ey - r * 0.025, r * 0.022 * (1 - closed * 1.6), P(WHITE))
        else:
            arc = skia.Path().addArc(skia.Rect.MakeXYWH(ex - r * 0.14, ey - r * 0.1, r * 0.28, r * 0.16), 15, 150)
            c.drawPath(arc, P("#2A1A12", stroke=r * 0.045))
        if old:
            c.drawCircle(ex, ey, r * 0.2, P("#6B4E3D", stroke=r * 0.03))
    if old:
        c.drawLine(cx - r * 0.16, ey, cx + r * 0.16, ey, P("#6B4E3D", stroke=r * 0.03))
    c.drawCircle(cx, cy + r * 0.15, r * 0.06, P("#E4AE84"))
    if smile > 0:
        for sg in (-1, 1):
            c.drawOval(skia.Rect.MakeXYWH(cx + sg * r * 0.55 - r * 0.14, cy + r * 0.22, r * 0.28, r * 0.14),
                       P(PINK, 0.45 * smile, blur=r * 0.04))
    my = cy + r * 0.48
    if old:
        mp = skia.Path().moveTo(cx - r * 0.3, cy + r * 0.34)
        mp.quadTo(cx, cy + r * 0.22, cx + r * 0.3, cy + r * 0.34)
        c.drawPath(mp, P("#E6E6E6", stroke=r * 0.1))
        my = cy + r * 0.52
    mw = r * (0.22 + 0.12 * smile)
    mth = skia.Path().moveTo(cx - mw, my - smile * r * 0.06)
    if sad > 0:
        wob = math.sin(t * 22) * r * 0.02 * sad
        mth.cubicTo(cx - mw * 0.3, my - r * 0.08 + wob, cx + mw * 0.3, my + r * 0.03 - wob, cx + mw, my - r * 0.02)
    else:
        mth.quadTo(cx, my + smile * r * 0.3, cx + mw, my - smile * r * 0.06)
    c.drawPath(mth, P("#7A3B2E", stroke=r * 0.05))
    if tears > 0:
        for sg in (-1, 1):
            for k in range(3):
                ph = ((t * 0.9 + k / 3 + (0.15 if sg > 0 else 0)) % 1.0)
                tx = cx + sg * (r * 0.4 + ph * r * 0.05)
                ty = ey + r * 0.12 + ph * r * 0.75
                a = tears * (1 - ph) * 0.95
                dp = skia.Path()
                rr = r * 0.055
                dp.moveTo(tx, ty - rr * 2.2)
                dp.quadTo(tx + rr * 1.1, ty - rr * 0.2, tx, ty + rr)
                dp.quadTo(tx - rr * 1.1, ty - rr * 0.2, tx, ty - rr * 2.2)
                c.drawPath(dp, P("#8FD3FF", a))
            c.drawLine(cx + sg * r * 0.4, ey + r * 0.1, cx + sg * r * 0.42, ey + r * 0.7, P("#8FD3FF", 0.35 * tears, stroke=r * 0.04))


def coin(c, x, y, r, rot=0, alpha=1.0):
    c.save()
    c.translate(x, y)
    c.scale(max(0.15, abs(math.cos(rot))), 1)
    c.drawCircle(0, 0, r, P("#E09B1B", alpha))
    c.drawCircle(0, -r * 0.06, r * 0.9, P("#FFD04A", alpha))
    c.drawCircle(0, -r * 0.06, r * 0.7, P("#E8A92A", alpha, stroke=r * 0.07))
    text(c, "RM", 0, -r * 0.06, r * 0.62, "#A8670A", "black", alpha=alpha)
    c.restore()


# ------------------------------------------------------------------ background
PALETTE = [  # time, top, bottom, glow
    (0.0, "#063440", "#01121A", "#19D3C5"),
    (1.75, "#2A1A12", "#0B0705", "#FFB547"),
    (10.5, "#1B2134", "#07080F", "#7FA7FF"),
    (15.9, "#101736", "#03040C", "#6F8BFF"),
    (20.5, "#2E2010", "#0D0904", "#FFB547"),
    (24.9, "#3E2410", "#120803", "#FFC870"),
    (33.8, "#341226", "#0E040A", "#FF7A9A"),
    (44.4, "#04424A", "#011218", "#19D3C5"),
]


def palette(t):
    cur = [hx(x) for x in PALETTE[0][1:]]
    for k in PALETTE[1:]:
        if t >= k[0]:
            f = eio(prog(t, k[0], 0.7))
            cur = [mix(cur[i], k[1 + i], f) for i in range(3)]
    return cur


PARTS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(6, 34), _rng.uniform(0.04, 0.2),
          _rng.uniform(10, 45), _rng.uniform(0, 6.28)) for _ in range(34)]


def draw_bg(c, t):
    top, bot, glow = palette(t)
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    e = env(t)
    soft_circle(c, CX, 760, 760 + 140 * e, glow, 0.22 + 0.28 * e)
    for x, y, r, a, sp, ph in PARTS:
        yy = (y - t * sp) % (H + 100) - 50
        xx = x + math.sin(t * 0.5 + ph) * 30
        soft_circle(c, xx, yy, r * (1 + 0.4 * e), glow, a * (0.7 + 0.6 * e))


def draw_overlay(c, t, frame):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.45), H * 0.72,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.62)],
                                               [0, 0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    g = skia.Paint()
    g.setAlphaf(0.07)
    g.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(GRAIN[frame % len(GRAIN)], skia.Rect.MakeWH(W, H), skia.SamplingOptions(), g)
    for tf in FLASHES:
        a = 0.55 * decay(t, tf, 14) if t >= tf else 0
        if a > 0.01:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, a))


FLASHES = [0.62, 1.75, 2.94, 8.48, 37.66, 44.4, 48.08, 49.55]
IMPACTS = [(0.62, 26), (2.94, 30), (8.48, 22), (35.46, 18), (37.66, 20), (48.08, 30), (54.58, 12)]


def camera(t):
    dx = dy = z = 0.0
    for ti, amp in IMPACTS:
        if t >= ti:
            k = math.exp(-(t - ti) * 9)
            dx += amp * k * math.sin((t - ti) * 73)
            dy += amp * k * math.cos((t - ti) * 57)
            z += 0.045 * (amp / 25) * math.exp(-(t - ti) * 6)
    z += 0.012 * env(t)
    return dx, dy, 1 + z


# ------------------------------------------------------------------ scenes
def s_hook(c, t):  # 0 - 1.75  "Saya jual kerusi urut."
    e = env(t)
    rays(c, CX, 760, 18, 1300, t * 25, TEAL, 0.22 * eo(prog(t, 0, 0.3)))
    rr = 120 + eo(prog(t, 0.62, 0.7)) * 900
    if t >= 0.62:
        c.drawCircle(CX, 760, rr, P(YELLOW, 0.8 * (1 - prog(t, 0.62, 0.7)), stroke=18))
    sc = pop(t, 0.0, 0.5) * (1 + 0.07 * decay(t, 0.62, 6))
    draw_chair(c, CX, 790, 900 * sc, glow=TEAL, glow_a=0.55 + 0.3 * e)
    text(c, "SAYA JUAL", CX, 250, 70, WHITE, "black", stroke=12, shadow=1, scale=pop(t, 0.0, 0.35))
    text(c, "KERUSI URUT", CX, 370, 170, YELLOW, "anton", stroke=16, shadow=1, scale=pop(t, 0.62, 0.4),
         glow=GOLD)


def film_strips(c, t, a):
    for x0 in (0, W - 70):
        c.drawRect(skia.Rect.MakeXYWH(x0, 0, 70, H), P("#000000", 0.7 * a))
        off = (t * 220) % 110
        for i in range(-1, 19):
            rrect(c, x0 + 18, i * 110 + off, 34, 60, 8, P("#F5E6C8", 0.55 * a))


def s_story(c, t):  # 1.75 - 4.35  "Tapi ini cerita sebenar."
    a = eo(prog(t, 1.75, 0.4))
    film_strips(c, t, a)
    gl = decay(t, 1.78, 10)
    land = eo(prog(t, 2.94, 0.3))
    ty = 560 - 170 * land
    for dx, cc in ((-10 * gl, "#FF3355"), (10 * gl, "#33E0FF")):
        if gl > 0.05:
            text(c, "TAPI...", CX + dx, ty, 190, cc, "anton", alpha=0.6 * gl)
    text(c, "TAPI...", CX, ty, 190, WHITE, "anton", stroke=14, shadow=1, scale=pop(t, 1.78, 0.35))
    if t >= 2.94:
        k = prog(t, 2.94, 0.16)
        sc = 2.6 - 1.6 * eo(k)
        al = clamp(k * 3)
        c.save()
        c.translate(CX, 820)
        c.rotate(-7)
        c.scale(sc, sc)
        rrect(c, -390, -230, 780, 460, 34, P(RED, al * 0.18))
        rrect(c, -390, -230, 780, 460, 34, P(RED, al, stroke=16))
        rrect(c, -365, -205, 730, 410, 24, P(RED, al * 0.8, stroke=5))
        text(c, "CERITA", 0, -95, 175, RED, "anton", alpha=al)
        text(c, "SEBENAR", 0, 95, 175, RED, "anton", alpha=al)
        c.restore()
        rng = np.random.default_rng(3)
        for i in range(26):
            ang = rng.uniform(0, 6.28)
            d = eo(prog(t, 2.98, 0.8)) * rng.uniform(250, 600)
            sparkle(c, CX + math.cos(ang) * d, 820 + math.sin(ang) * d * 0.7, rng.uniform(6, 16), "#F5E6C8",
                    0.8 * (1 - prog(t, 2.98, 0.8)))


def s_question(c, t):  # 4.35 - 10.5
    qa = pop(t, 4.48, 0.45) * (1 - eo(prog(t, 5.45, 0.25)))
    if qa > 0.01:
        text(c, "?", CX, 700, 640, YELLOW, "anton", stroke=20, shadow=1, scale=qa,
             rot=math.sin(t * 7) * 8, glow=GOLD)
        text(c, "KORANG TAHU TAK", CX, 300, 96, WHITE, "anton", stroke=12, shadow=1, scale=qa)
    gx, gy, sp = CX, 830, 250
    bukan = t >= 8.48
    for i in range(9):
        r, cc = divmod(i, 3)
        x, y = gx + (cc - 1) * sp, gy + (r - 1) * 230
        s = pop(t, 5.68 + i * 0.2, 0.35) * 1.75
        if s <= 0:
            continue
        gold = prog(t, 9.48 + i * 0.05, 0.2)
        colr = mix("#CFE3EA", GOLD, gold)
        c.save()
        c.translate(x, y)
        c.scale(s / 1.75, s / 1.75)
        c.translate(-x, -y)
        icon_person(c, x, y + 40, 1.75, colr)
        hs = pop(t, 9.48 + i * 0.05, 0.4)
        if hs > 0:
            bob = math.sin(t * 5 + i) * 6
            c.drawPath(heart_path(x + 58, y - 70 + bob, 44 * hs), P(PINK))
        c.restore()
    if bukan:
        text(c, "BUKAN", CX, 300, 200, RED, "anton", stroke=16, shadow=1, scale=pop(t, 8.48, 0.35), glow="#FF0022")
        if t >= 9.28:
            s = pop(t, 9.28, 0.3)
            text(c, "UNTUK DIRI SENDIRI", CX, 450, 88, WHITE, "anton", stroke=10, shadow=1, scale=s)
            wdt = tw("UNTUK DIRI SENDIRI", 88) / 2
            f = eo(prog(t, 9.75, 0.3))
            if f > 0:
                c.drawLine(CX - wdt - 10, 455, CX - wdt - 10 + (2 * wdt + 20) * f, 445, P(RED, stroke=12))


def calendar(c, x, y, s, num, flip=0.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rrect(c, -160, -150, 320, 320, 36, P("#000000", 0.4, blur=14))
    rrect(c, -160, -160, 320, 320, 36, P(WHITE))
    c.save()
    c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-160, -160, 320, 320), 36, 36))
    c.drawRect(skia.Rect.MakeXYWH(-160, -160, 320, 90), P(RED))
    c.restore()
    for sg in (-1, 1):
        rrect(c, sg * 80 - 12, -190, 24, 70, 12, P("#3A3A3A"))
    text(c, "MINGGU", 0, -115, 44, WHITE, "black")
    c.save()
    c.translate(0, 45)
    c.scale(1, max(0.05, abs(math.cos(flip * math.pi))))
    text(c, str(num), 0, 0, 170, INK, "anton")
    c.restore()
    c.restore()


def s_abang(c, t):  # 10.5 - 13.45
    mv = eio(prog(t, 11.85, 0.45))
    cx_, cy_, cs = CX + (250 - CX) * mv, 640 + (330 - 640) * mv, 1.2 - 0.62 * mv
    flips = prog(t, 10.72, 0.8)
    num = 12 - int(flips * 7)
    calendar(c, cx_, cy_, cs * pop(t, 10.55, 0.4), num, (flips * 7) % 1)
    text(c, "MINGGU LEPAS", CX, 940, 120, YELLOW, "anton", stroke=12, shadow=1,
         scale=pop(t, 10.72, 0.4), alpha=1 - mv)
    if t >= 11.9:
        wk = eo(prog(t, 11.95, 1.15))
        x = -200 + (CX + 200) * wk
        sl = eio(prog(t, 13.45, 0.45))  # same slide as s_ayah, so the cross-fade lines up
        x += (300 - CX) * sl
        person(c, x, 1180, 1.5 - 0.2 * sl, body=TEAL, walk=t * 9 if wk < 0.98 else None)
        ts = pop(t, 12.22, 0.4)
        if ts > 0:
            c.save()
            c.translate(x, 520)
            c.scale(ts, ts)
            rrect(c, -150, -55, 300, 110, 55, P(YELLOW))
            text(c, "ABANG", 0, 0, 72, INK, "anton")
            c.drawPath(skia.Path().moveTo(-18, 52).lineTo(18, 52).lineTo(0, 78).close(), P(YELLOW))
            c.restore()


def s_ayah(c, t):  # 13.45 - 20.55
    night = eio(prog(t, 15.95, 0.6))
    sl = eio(prog(t, 13.45, 0.45))
    person(c, CX + (300 - CX) * sl, 1180, 1.5 - 0.2 * sl, body=TEAL, alpha=1 - night)
    bs = pop(t, 13.62, 0.4) * (1 - night)
    if bs > 0.01:
        c.save()
        c.translate(640, 430)
        c.scale(bs, bs)
        rrect(c, -260, -120, 520, 240, 60, P(WHITE))
        c.drawPath(skia.Path().moveTo(-200, 90).lineTo(-140, 100).lineTo(-300, 210).close(), P(WHITE))
        text(c, "\"AYAH SAYA", 0, -42, 76, INK, "anton", alpha=1)
        text(c, "DAH TUA...\"", 0, 48, 76, RED if t >= 15.04 else "#9AA7AE", "anton")
        c.restore()
    fx = 760 + (CX - 760) * night
    fa = eo(prog(t, 14.58, 0.4))
    bow = eio(prog(t, 18.0, 0.8))
    pain = t >= 16.74 and t < 18.2
    shake = math.sin(t * 60) * 5 * (1 if pain else 0)
    person(c, fx + shake, 1180 + (1 - fa) * 40, 1.45 + 0.15 * night, body="#8C6E5A", old=True, alpha=fa, bow=bow)
    if night > 0:
        my = 420 - 260 * night
        moon = skia.Op(skia.Path().addCircle(930, my, 62), skia.Path().addCircle(962, my - 22, 56), skia.kDifference_PathOp)
        c.drawCircle(930, my, 100, P("#FFF3C4", 0.18 * night, blur=30))
        c.drawPath(moon, P("#FFF3C4", night))
        rng = np.random.default_rng(11)
        for i in range(22):
            sx, sy = rng.uniform(80, 1000), rng.uniform(380, 1100)
            tw_ = 0.5 + 0.5 * math.sin(t * 3 + i * 1.7)
            sparkle(c, sx, sy, rng.uniform(5, 13), WHITE, night * (0.3 + 0.6 * tw_))
        text(c, "SETIAP MALAM", CX, 300, 110, "#BFD0FF", "anton", stroke=10, shadow=1,
             scale=pop(t, 16.04, 0.4), alpha=1 - prog(t, 16.7, 0.2))
    if t >= 16.74:
        dim = 1 - eo(prog(t, 18.0, 0.6))
        px, py = CX + 16, 1180 - 1.6 * 200
        for k in range(3):
            ph = ((t - 16.74) * 1.6 + k / 3) % 1
            c.drawCircle(px, py, 40 + ph * 210, P(RED, (1 - ph) * 0.8 * dim, stroke=10))
        c.drawCircle(px, py, 70, P(RED, 0.5 * dim, blur=30))
        for sg in (-1, 1):
            zz = skia.Path().moveTo(px + sg * 130, py - 90).lineTo(px + sg * 100, py - 40).lineTo(px + sg * 150, py - 20) \
                .lineTo(px + sg * 115, py + 40)
            c.drawPath(partial(zz, eo(prog(t, 16.8, 0.2))), P(YELLOW, dim, stroke=12))
        text(c, "SAKIT PINGGANG", CX, 300, 120, RED, "anton", stroke=12, shadow=1, scale=pop(t, 16.74, 0.35),
             alpha=dim, glow="#FF0022")
    if t >= 18.3:
        a = eo(prog(t, 18.3, 0.4))
        bx, by = CX + 270, 470
        c.drawCircle(CX + 110, 590, 14 * a, P(WHITE, 0.85 * a))
        c.drawCircle(CX + 160, 545, 22 * a, P(WHITE, 0.85 * a))
        rrect(c, bx - 120 * a, by - 70 * a, 240 * a, 140 * a, 70 * a, P(WHITE, 0.92 * a))
        for i in range(3):
            da = clamp((t - 18.6 - i * 0.3) * 4)
            c.drawCircle(bx - 60 + i * 60, by, 16, P(INK, da * a))
        text(c, "TAK PERNAH MINTA APA-APA", CX, 300, 84, WHITE, "anton", stroke=10, shadow=1,
             scale=pop(t, 19.02, 0.4))


COIN_T = [21.86, 22.16, 22.4, 22.55, 22.7, 22.88, 23.05]


def jar(c, x, y, s, level, t):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    body = skia.Path().addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-170, -190, 340, 400), 70, 70))
    c.drawPath(body, P("#9FE7FF", 0.16))
    c.save()
    c.clipPath(body, doAntiAlias=True)
    top = 210 - 400 * level
    wave = skia.Path().moveTo(-180, 220)
    for i in range(0, 37):
        xx = -180 + i * 10
        wave.lineTo(xx, top + math.sin(xx * 0.05 + t * 6) * 6)
    wave.lineTo(180, 220).close()
    c.drawPath(wave, P("#FFC23D"))
    for i in range(int(level * 9)):
        c.drawCircle(-120 + (i * 83) % 240, 180 - i * 40, 26, P("#E39A16", 0.6))
    c.restore()
    c.drawPath(body, P("#DFF7FF", 0.9, stroke=10))
    rrect(c, -130, -230, 260, 50, 16, P("#7A5230"))
    c.drawLine(-110, -150, -110, 120, P(WHITE, 0.35, stroke=14))
    c.restore()


def s_duit(c, t):  # 20.55 - 24.85
    mv = eio(prog(t, 23.1, 0.4))
    jx, jy, js = CX, 780 - 150 * mv, 1.0 - 0.25 * mv
    landed = sum(1 for ct in COIN_T if t >= ct + 0.34)
    lvl = 0.06 + 0.12 * landed
    jar(c, jx, jy, js * pop(t, 20.65, 0.45), lvl, t)
    for i, ct in enumerate(COIN_T):
        if ct <= t < ct + 0.36:
            k = prog(t, ct, 0.34)
            coin(c, jx + (i % 3 - 1) * 40, 470 + (jy - 160 * js - 470) * k * k, 58, rot=t * 14 + i)
    text(c, "KUMPUL DUIT", CX, 260, 110, YELLOW, "anton", stroke=12, shadow=1, scale=pop(t, 21.86, 0.35),
         alpha=1 - mv)
    text(c, "SIKIT-SIKIT", CX, 380, 96, WHITE, "anton", stroke=10, shadow=1, scale=pop(t, 22.4, 0.35),
         alpha=1 - mv)
    if t >= 23.1:
        s = pop(t, 23.15, 0.4)
        c.save()
        c.translate(CX, 1040)
        c.scale(s, s)
        rrect(c, -440, -150, 880, 300, 40, P("#000000", 0.35, blur=16))
        rrect(c, -440, -160, 880, 300, 40, P(WHITE))
        text(c, "PAKET BULANAN", 0, -88, 74, INK, "anton")
        months = ["JAN", "FEB", "MAC", "APR", "MEI", "JUN"]
        for i, m in enumerate(months):
            x = -350 + i * 140
            on = t >= 23.5 + i * 0.13
            rrect(c, x - 58, -20, 116, 116, 24, P(TEAL if on else "#E3EBEE"))
            text(c, m, x, 18, 36, WHITE if on else "#7A8A90", "black")
            if on:
                c.drawPath(partial(check_path(x, 62, 34), eo(prog(t, 23.5 + i * 0.13, 0.2))), P(WHITE, stroke=8))
        c.restore()


def gift_box(c, x, y, lid_t):
    w, h = 560, 300
    rrect(c, x - w / 2, y - h / 2, w, h, 18, P("#0E6E72"))
    c.drawRect(skia.Rect.MakeXYWH(x - 40, y - h / 2, 80, h), P(YELLOW))
    if lid_t < 1:
        k = eo(lid_t)
        c.save()
        c.translate(x - 420 * k, y - h / 2 - 30 - 700 * k + 900 * k * k)
        c.rotate(-60 * k)
        rrect(c, -w / 2 - 20, -45, w + 40, 90, 16, P("#13878B", 1 - k * 0.6))
        c.drawRect(skia.Rect.MakeXYWH(-40, -45, 80, 90), P(YELLOW, 1 - k * 0.6))
        c.restore()


def s_hantar(c, t):  # 24.85 - 33.8
    fa = 1 - eio(prog(t, 27.85, 0.45))
    if fa > 0.01:
        c.saveLayerAlpha(None, int(fa * 255))
        rise = eo(prog(t, 25.98, 0.9))
        rays(c, CX, 700, 16, 1200, t * 12, "#FFE2A0", 0.32 * rise)
        bx, by = CX, 1100 + 400 * eio(prog(t, 26.4, 0.5))
        c.save()
        c.clipRect(skia.Rect.MakeXYWH(0, 0, W, by + 100))
        draw_chair(c, CX, by - 330 * 0 + (680 - by) * rise + (1 - rise) * 120, 760, alpha=clamp(rise * 3),
                   glow="#FFD88A", glow_a=0.7)
        c.restore()
        if by < H + 200:
            gift_box(c, bx, by, prog(t, 25.9, 0.7))
        rng = np.random.default_rng(5)
        for i in range(18):
            ang = rng.uniform(0, 6.28)
            d = 200 + rng.uniform(0, 360) * rise
            sparkle(c, CX + math.cos(ang + t * 0.3) * d, 700 + math.sin(ang + t * 0.3) * d, rng.uniform(8, 20),
                    "#FFF1C2", rise * (0.4 + 0.6 * math.sin(t * 4 + i) ** 2), rot=t * 60)
        text(c, "HARI PENGHANTARAN", CX, 230, 96, YELLOW, "anton", stroke=10, shadow=1, scale=pop(t, 25.08, 0.4),
             alpha=1 - prog(t, 26.45, 0.15))
        text(c, "AYAH DUDUK...", CX, 230, 92, WHITE, "anton", stroke=10, shadow=1, scale=pop(t, 26.56, 0.4))
        c.restore()
    if t >= 27.85:
        fin = eo(prog(t, 27.85, 0.5))
        sp = eio(prog(t, 31.5, 0.6))
        fx, fy, fr = CX + (300 - CX) * sp, 720 + 40 * sp, 270 - 95 * sp
        closed = eio(prog(t, 28.44, 0.3))
        smile = eio(prog(t, 30.55, 0.45))
        relax = closed * (1 - sp)
        for k in range(3):
            ph = (t * 0.45 + k / 3) % 1
            c.drawCircle(fx, fy, fr * (1.05 + ph * 0.9), P("#FFE2A0", (1 - ph) * 0.45 * relax, stroke=6))
        c.save()
        c.translate(fx, fy)
        c.scale(fin, fin)
        c.translate(-fx, -fy)
        face(c, fx, fy, fr, True, closed, smile, 0, t)
        c.restore()
        if smile > 0:
            for i in range(7):
                ph = ((t - 30.6) * 0.5 + i / 7) % 1
                hxp = fx + math.sin(i * 2.1 + t) * fr * 1.1
                c.drawPath(heart_path(hxp, fy - fr * 0.6 - ph * 420, 30 + 10 * (i % 3)), P(PINK, smile * (1 - ph)))
        if sp <= 0.01:
            text(c, "PEJAM MATA", CX, 1140, 96, "#FFE2A0", "anton", stroke=10, shadow=1,
                 scale=pop(t, 28.44, 0.4), alpha=1 - prog(t, 29.6, 0.2))
            text(c, "SENYUM", CX, 1140, 120, YELLOW, "anton", stroke=12, shadow=1, scale=pop(t, 30.68, 0.4),
                 glow=GOLD)
        if t >= 31.55:
            ai = eo(prog(t, 31.6, 0.5))
            ax_, ay = 780, 760
            c.save()
            c.translate(ax_ + (1 - ai) * 300, ay)
            face(c, 0, 0, 175, False, 1.0, 0, eo(prog(t, 32.6, 0.4)), t, sad=eo(prog(t, 32.4, 0.4)))
            c.restore()
            text(c, "AYAH", 300, 1010, 64, "#FFE2A0", "anton", stroke=8, alpha=ai)
            text(c, "ABANG", 780, 1010, 64, "#8FD3FF", "anton", stroke=8, alpha=ai)
            text(c, "YANG MENANGIS", CX, 260, 110, "#8FD3FF", "anton", stroke=12, shadow=1,
                 scale=pop(t, 32.82, 0.4))


def clock(c, x, y, r, t, spin):
    c.drawCircle(x, y + 10, r, P("#000000", 0.4, blur=20))
    c.drawCircle(x, y, r, P(WHITE))
    c.drawCircle(x, y, r * 0.92, P(GOLD, stroke=r * 0.05))
    for i in range(12):
        a = math.radians(i * 30)
        l = r * (0.14 if i % 3 == 0 else 0.07)
        c.drawLine(x + math.cos(a) * (r * 0.8 - l), y + math.sin(a) * (r * 0.8 - l), x + math.cos(a) * r * 0.8,
                   y + math.sin(a) * r * 0.8, P(INK, stroke=r * (0.04 if i % 3 == 0 else 0.022)))
    am = math.radians(-90 + spin * 360)
    ah = math.radians(-90 + spin * 30 + 60)
    c.drawLine(x, y, x + math.cos(ah) * r * 0.45, y + math.sin(ah) * r * 0.45, P(INK, stroke=r * 0.07))
    c.drawLine(x, y, x + math.cos(am) * r * 0.68, y + math.sin(am) * r * 0.68, P(RED, stroke=r * 0.04))
    c.drawCircle(x, y, r * 0.06, P(INK))


def s_masa(c, t):  # 33.8 - 40.3
    out = eio(prog(t, 36.8, 0.35))
    if out < 1:
        c.saveLayerAlpha(None, int((1 - out) * 255))
        dim = t >= 35.46
        cs = pop(t, 34.0, 0.45)
        draw_chair(c, CX - out * 300, 720, 640 * cs, dim=dim, glow=None if dim else "#FF9AB0", glow_a=0.5)
        if dim:
            for k, (a0, a1) in enumerate((((-260, -260), (260, 260)), ((260, -260), (-260, 260)))):
                f = eo(prog(t, 35.46 + k * 0.14, 0.18))
                (x0, y0), (x1, y1) = a0, a1
                c.drawLine(CX + x0, 720 + y0, CX + x0 + (x1 - x0) * f, 720 + y0 + (y1 - y0) * f, P(RED, stroke=40))
        text(c, "ORANG BUKAN", CX, 230, 96, WHITE, "anton", stroke=10, shadow=1, scale=pop(t, 34.78, 0.35))
        text(c, "BELI KERUSI", CX, 345, 110, RED if dim else WHITE, "anton", stroke=12, shadow=1,
             scale=pop(t, 35.78, 0.35))
        c.restore()
    if t >= 37.0:
        hb = 1 + 0.06 * (decay(t, 38.38, 6) + decay(t, 39.1, 6) + decay(t, 39.46, 6))
        hs = pop(t, 38.38, 0.5)
        if hs > 0:
            c.drawPath(heart_path(CX, 760, 520 * hs * hb), P(PINK, 0.95))
            c.drawPath(heart_path(CX, 760, 560 * hs * hb), P(PINK, 0.35, blur=30))
        spin = 6 * eo(prog(t, 37.02, 1.6)) + (t - 37.02) * 0.05
        clock(c, CX, 720, 230 * pop(t, 37.02, 0.45), t, spin)
        text(c, "BELI MASA", CX, 270, 170, YELLOW, "anton", stroke=16, shadow=1, scale=pop(t, 37.66, 0.35),
             glow=GOLD)
        if t >= 38.38:
            text(c, "UNTUK JAGA ORANG TERSAYANG", CX, 1150, 70, WHITE, "anton", stroke=10, shadow=1,
                 scale=pop(t, 38.5, 0.4))
        for i in range(8):
            if t < 38.5:
                break
            ph = ((t - 38.5) * 0.4 + i / 8) % 1
            c.drawPath(heart_path(150 + (i * 137) % 800, 1150 - ph * 900, 26), P(PINK, (1 - ph) * 0.8))


def s_balas(c, t):  # 40.3 - 44.4
    steps = [42.88, 43.24, 43.52, 43.76]
    lvl = 0.12
    for i, st in enumerate(steps):
        lvl += (0.88 / 4) * eo(prog(t, st, 0.25))
    beat = sum(decay(t, st, 7) for st in steps)
    weak = 0.02 * math.sin(t * 5) if t < 42.7 else 0
    s = pop(t, 40.4, 0.5) * (1 + 0.08 * beat + weak)
    hp = heart_path(CX, 760, 470 * s)
    c.drawPath(heart_path(CX, 760, 470 * s), P(PINK, 0.25 * lvl, blur=50))
    c.save()
    c.clipPath(hp, doAntiAlias=True)
    c.drawPath(hp, P("#3A1A2A", 0.9))
    top = 760 + 430 * s - 860 * s * lvl
    wv = skia.Path().moveTo(0, H)
    for i in range(0, 56):
        xx = i * 20
        wv.lineTo(xx, top + math.sin(xx * 0.03 + t * 5) * 14)
    wv.lineTo(W, H).close()
    gp = skia.Paint(AntiAlias=True)
    gp.setShader(skia.GradientShader.MakeLinear([skia.Point(0, top), skia.Point(0, top + 600)],
                                                [col("#FF8FA8"), col("#E8335A")]))
    c.drawPath(wv, gp)
    c.restore()
    c.drawPath(hp, P(WHITE, stroke=16))
    pct = int(round(100 * clamp((lvl - 0.12) / 0.88)))
    if t >= 42.8:
        text(c, f"{pct}%", CX, 760, 120, WHITE, "anton", stroke=10, shadow=1)
    text(c, "PENAT MAK AYAH", CX, 260, 120, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 40.54, 0.4),
         alpha=1 - prog(t, 42.6, 0.2))
    text(c, "BALAS SIKIT-SIKIT", CX, 260, 120, YELLOW, "anton", stroke=12, shadow=1, scale=pop(t, 42.72, 0.4),
         glow=GOLD)
    if t >= 44.0:
        rng = np.random.default_rng(9)
        for i in range(20):
            ang = rng.uniform(0, 6.28)
            d = eo(prog(t, 44.0, 0.6)) * rng.uniform(250, 520)
            sparkle(c, CX + math.cos(ang) * d, 760 + math.sin(ang) * d, rng.uniform(10, 22), YELLOW,
                    1 - prog(t, 44.0, 0.6), rot=t * 90)


def confetti(c, t, t0, n=70, seed=4):
    if t < t0:
        return
    rng = np.random.default_rng(seed)
    dt = t - t0
    cols = [YELLOW, TEAL, PINK, WHITE, "#7FA7FF"]
    for i in range(n):
        vx, vy = rng.uniform(-900, 900), rng.uniform(-1900, -700)
        x = CX + vx * dt
        y = 900 + vy * dt + 1500 * dt * dt
        if y > H + 50:
            continue
        c.save()
        c.translate(x, y)
        c.rotate(rng.uniform(0, 360) + dt * rng.uniform(200, 700))
        c.drawRect(skia.Rect.MakeXYWH(-12, -6, 24, 12), P(cols[i % 5], 1 - prog(t, t0 + 1.6, 0.5)))
        c.restore()


def battery(c, x, y, s, lvl):
    rrect(c, x - 60 * s, y - 32 * s, 120 * s, 64 * s, 12 * s, P(INK, stroke=8 * s))
    rrect(c, x + 62 * s, y - 14 * s, 12 * s, 28 * s, 4 * s, P(INK))
    rrect(c, x - 50 * s, y - 22 * s, 100 * s * lvl, 44 * s, 6 * s, P(RED))


def s_kalau(c, t):  # 44.4 - 49.55
    out = eio(prog(t, 48.0, 0.3))
    if out < 1:
        c.saveLayerAlpha(None, int((1 - out) * 255))
        k = eo(prog(t, 44.6, 0.45))
        x = -600 + (CX + 600) * k
        c.save()
        c.translate(x, 560)
        rrect(c, -440, -170, 880, 340, 44, P("#000000", 0.35, blur=18))
        rrect(c, -440, -180, 880, 340, 44, P(WHITE))
        person(c, -350, 130, 0.62, body="#8C6E5A", old=True)
        person(c, -235, 130, 0.6, body=PINK, hair="#CFCFCF", female=True)
        text(c, "ADA MAK AYAH?", 150, -10, 86, INK, "anton")
        c.restore()
        text(c, "ATAU", CX, 805, 70, YELLOW, "anton", stroke=10, shadow=1, scale=pop(t, 46.24, 0.35))
        k2 = eo(prog(t, 46.64, 0.45))
        x2 = W + 600 - (600 + CX) * k2
        c.save()
        c.translate(x2, 1050)
        rrect(c, -440, -170, 880, 340, 44, P("#000000", 0.35, blur=18))
        rrect(c, -440, -180, 880, 340, 44, P(WHITE))
        person(c, -350, 130, 0.62, body="#3E5C76", walk=None)
        c.drawCircle(-315, -100, 9, P("#5BC0FF"))
        battery(c, -215, -110, 0.7, 0.18 + 0.05 * math.sin(t * 8))
        text(c, "PENAT KERJA?", 150, -10, 86, INK, "anton")
        c.restore()
        c.restore()
    if t >= 48.08:
        rays(c, CX, 760, 20, 1400, t * 30, YELLOW, 0.25)
        text(c, "JOM", CX, 640, 330, YELLOW, "anton", stroke=22, shadow=1, scale=pop(t, 48.08, 0.4),
             rot=-4, glow=GOLD)
        text(c, "CUBA DULU!", CX, 900, 170, WHITE, "anton", stroke=16, shadow=1, scale=pop(t, 48.76, 0.4), rot=-4)
        confetti(c, t, 48.08)


CTA = [(49.74, "TRY PERCUMA", YELLOW), (50.8, "SAYA DATANG KE RUMAH", WHITE),
       (52.1, "ADA PAKET BULANAN", WHITE), (53.34, "TAKLAH BERAT SANGAT", WHITE)]


def s_cta(c, t):  # 49.55 - 54.35
    e = env(t)
    rays(c, CX, 520, 18, 900, t * 20, TEAL, 0.28)
    draw_chair(c, CX, 540, 620 * pop(t, 49.6, 0.45) * (1 + 0.02 * e), glow=TEAL, glow_a=0.5 + 0.3 * e)
    rrect(c, CX - 330, 140, 660, 92, 46, P(TEAL, pop(t, 49.6, 0.4)))
    text(c, "KERUSI URUT COWAY", CX, 186, 48, WHITE, "black", scale=pop(t, 49.6, 0.4))
    for i, (st, label, colr) in enumerate(CTA):
        k = eo(prog(t, st, 0.35))
        if k <= 0:
            continue
        y = 950 + i * 135
        x = CX + (1 - k) * 700
        rrect(c, x - 440, y - 54, 880, 108, 54, P("#000000", 0.35, blur=10))
        rrect(c, x - 440, y - 58, 880, 108, 54, P("#0B2E36", 0.92))
        rrect(c, x - 440, y - 58, 880, 108, 54, P(TEAL, 0.9, stroke=4))
        c.drawCircle(x - 380, y - 4, 38, P(TEAL))
        c.drawPath(partial(check_path(x - 380, y - 4, 40), eo(prog(t, st + 0.15, 0.25))), P(WHITE, stroke=10))
        text(c, label, x - 320, y - 4, 56, colr, "black", align="l", scale=1 + 0.08 * decay(t, st, 6))


def button(c, x, y, w, h, label, bg, fg, icon, s, tap_t, t):
    if s <= 0:
        return
    press = 1 - 0.07 * math.sin(math.pi * prog(t, tap_t, 0.25))
    c.save()
    c.translate(x, y)
    c.scale(s * press, s * press)
    rrect(c, -w / 2, -h / 2 + 8, w, h, h / 2, P("#000000", 0.4, blur=14))
    rrect(c, -w / 2, -h / 2, w, h, h / 2, P(bg))
    ix = -w / 2 + h * 0.62
    if icon == "chat":
        rrect(c, ix - 34, -28, 68, 50, 16, P(fg))
        c.drawPath(skia.Path().moveTo(ix - 18, 18).lineTo(ix - 26, 36).lineTo(ix + 2, 20).close(), P(fg))
        for k in (-1, 0, 1):
            c.drawCircle(ix + k * 16, -3, 5, P(bg))
    else:
        for k in (-1, 1):
            c.save()
            c.translate(ix + k * 14, k * -10)
            c.rotate(-45)
            rrect(c, -30, -14, 60, 28, 14, P(fg, stroke=9))
            c.restore()
    text(c, label, 30, 0, 66, fg, "anton")
    c.restore()
    if t >= tap_t:
        k = prog(t, tap_t, 0.5)
        c.drawCircle(x + w * 0.25, y + 10, 30 + 140 * eo(k), P(WHITE, 0.5 * (1 - k), stroke=8))
        c.drawCircle(x + w * 0.25, y + 10, 26, P(WHITE, 0.6 * (1 - k)))


def s_end(c, t):  # 54.35 - 60
    e = env(t)
    rays(c, CX, 600, 20, 1100, t * 18, TEAL, 0.3 + 0.2 * e)
    draw_chair(c, CX, 600, 700 * pop(t, 54.4, 0.45) * (1 + 0.015 * math.sin(t * 2)), glow=TEAL, glow_a=0.6 + 0.3 * e)
    button(c, CX, 1040, 760, 130, "DM SAYA", YELLOW, INK, "chat", pop(t, 54.58, 0.4), 54.95, t)
    button(c, CX, 1200, 760, 130, "LINK DI BIO", WHITE, INK, "link", pop(t, 56.18, 0.4), 56.6, t)
    if t >= 56.92:
        k = eo(prog(t, 57.6, 0.5))
        text(c, "SAYA", CX, 1335, 50, "#BFE9E5", "black", scale=pop(t, 56.92, 0.3))
        text(c, "ALIFF SHAFIQ", CX, 1420, 120, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 57.6, 0.4),
             glow=TEAL)
        c.drawLine(CX - 300 * k, 1500, CX + 300 * k, 1500, P(YELLOW, stroke=8))


SCENES = [
    (0.0, 1.75, s_hook), (1.75, 4.35, s_story), (4.35, 10.5, s_question), (10.5, 13.45, s_abang),
    (13.45, 20.55, s_ayah), (20.55, 24.85, s_duit), (24.85, 33.8, s_hantar), (33.8, 40.3, s_masa),
    (40.3, 44.4, s_balas), (44.4, 49.55, s_kalau), (49.55, 54.35, s_cta), (54.35, DUR + 1, s_end),
]
XF = 0.3  # cross-fade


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
        sc = 1 + 0.05 * (1 - a_in) - 0.04 * (1 - a_out)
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
        still(float(sys.argv[2]), sys.argv[3])
        return
    out_dir = os.path.join(REPO, "output")
    tmp = os.path.join(out_dir, "_parts")
    os.makedirs(tmp, exist_ok=True)
    n = os.cpu_count() or 4
    per = math.ceil(NFRAMES / (n * 3))
    jobs = [(s, min(NFRAMES, s + per), os.path.join(tmp, f"p{i:03d}.mp4"))
            for i, s in enumerate(range(0, NFRAMES, per))]
    with Pool(n) as pool:
        for i, p in enumerate(pool.imap(render_range, jobs)):
            print(f"  part {i + 1}/{len(jobs)} done", flush=True)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as fh:
        fh.writelines(f"file '{j[2]}'\n" for j in jobs)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    os.path.join(out_dir, "_video_only.mp4")], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", os.path.join(out_dir, "_video_only.mp4"))


if __name__ == "__main__":
    main()
