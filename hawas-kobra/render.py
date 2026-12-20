#!/usr/bin/env python3
"""Render the Hawas Kobra perfume video (1080x1920, 30 fps), frame by frame.

Every scene and animation beat is keyed to a word of the voiceover (see `at()`), so when the
real voiceover replaces the draft timings in captions.json, the whole video re-syncs by itself.

    python3 hawas-kobra/render.py                      # full render -> output/_hk_video.mp4
    python3 hawas-kobra/render.py --still 8.5 a.png    # one frame, for checking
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
FONTS = os.path.join(REPO, "video", "fonts")
VOICE = os.path.join(REPO, "assets", "hawas-kobra-voice.mp3")
W, H, FPS = 1080, 1920, 30
CX = W / 2

# ------------------------------------------------------------------ words & timing
WORDS = json.load(open(os.path.join(HERE, "captions.json"), encoding="utf-8"))


def _key(w):
    return w.strip(".,?!…").lower()


def at(word, n=1, end=False):
    """Start (or end) time of the n-th time `word` is spoken."""
    k = 0
    for w in WORDS:
        if _key(w["w"]) == word:
            k += 1
            if k == n:
                return w["e"] if end else w["s"]
    raise KeyError(f"word not in captions: {word!r} #{n}")


DUR = max(30.0, math.ceil((WORDS[-1]["e"] + 1.0) * 2) / 2)
NFRAMES = int(round(DUR * FPS))

# scene boundaries, from the words
T_REVEAL = at("kenalkan") - 0.15
T_TOP = at("bukaan") - 0.15
T_HEART = at("lepas") - 0.15
T_BASE = at("dasarnya") - 0.15
T_USE = at("sesuai") - 0.15
T_LONG = at("ramai") - 0.15
T_CTA = at("nak", 2) - 0.15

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


GOLD, GOLD_L, EMER, EMER_D = "#E8C46A", "#FFF1B8", "#19B37E", "#06281D"
WHITE, INK, RED, YELLOW, ORANGE = "#FFFFFF", "#0A120E", "#FF4D5A", "#FFD23F", "#FF9A1F"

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


# ------------------------------------------------------------------ fonts
FONT_FILES = {"anton": "Anton-Regular.ttf", "black": "Poppins-Black.ttf", "xb": "Poppins-ExtraBold.ttf",
              "bold": "Poppins-Bold.ttf"}
TF = {k: skia.Typeface.MakeFromFile(os.path.join(FONTS, v)) for k, v in FONT_FILES.items()}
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


# ------------------------------------------------------------------ loudness (voice, or music for the draft)
def load_env():
    src = VOICE if os.path.exists(VOICE) else os.path.join(REPO, "output", "_hk_music.wav")
    if not os.path.exists(src):
        return np.full(NFRAMES, 0.3)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop = 16000 // FPS
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(a) else 0
                    for i in range(NFRAMES)])
    rms = rms / (np.percentile(rms[rms > 0], 95) + 1e-9) if (rms > 0).any() else rms
    out = np.zeros(NFRAMES)
    v = 0.0
    for i, x in enumerate(np.clip(rms, 0, 1.2)):
        v = x if x > v else v * 0.82 + x * 0.18
        out[i] = v
    return np.clip(out, 0, 1)


ENV = load_env()


def env(t):
    return float(ENV[min(NFRAMES - 1, max(0, int(t * FPS)))])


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


def lin(x0, y0, x1, y1, colors, pos=None, a=1.0):
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(x0, y0), skia.Point(x1, y1)],
                                               [col(c, a) for c in colors], pos))
    return p


def rad(x, y, r, colors, pos=None, a=1.0):
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r, [col(c, a) for c in colors], pos))
    return p


def text(c, s, x, y, size, colr=WHITE, fnt="anton", stroke=0, stroke_col=INK, shadow=0.0,
         alpha=1.0, scale=1.0, rot=0.0, glow=None, align="c", paint=None):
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
    if paint is not None:
        paint.setAlphaf(alpha)
        c.drawString(s, ox, base, f, paint)
    else:
        c.drawString(s, ox, base, f, P(colr, alpha))
    c.restore()
    return w * scale


def gold_text(c, s, x, y, size, fnt="anton", alpha=1.0, scale=1.0, stroke=10, glow=GOLD):
    m = font(fnt, size).getMetrics()
    top = y + (m.fAscent - m.fDescent) / 2
    g = lin(0, top, 0, top + (m.fDescent - m.fAscent), ["#FFF6CF", "#F2D27A", "#B8892F", "#F6DD8C"],
            [0, 0.45, 0.62, 1])
    return text(c, s, x, y, size, fnt=fnt, stroke=stroke, stroke_col="#1B1206", shadow=1, alpha=alpha,
                scale=scale, glow=glow, paint=g)


def tw(s, size, fnt="anton"):
    return font(fnt, size).measureText(s)


def rrect(c, x, y, w, h, r, paint):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r), paint)


def soft_circle(c, x, y, r, colr, a):
    if a <= 0.003 or r <= 0:
        return
    c.drawCircle(x, y, r, _soft(x, y, r, colr, a))


def _soft(x, y, r, colr, a):
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(
        skia.Point(x, y), r, [col(colr, a), col(colr, a * 0.35), col(colr, 0)], [0, 0.45, 1]))
    return p


def partial(path, f):
    if f >= 1:
        return path
    pm = skia.PathMeasure(path, False)
    d = skia.Path()
    if f > 0:
        pm.getSegment(0, pm.getLength() * f, d, True)
    return d


def check_path(x, y, s):
    return skia.Path().moveTo(x - 0.5 * s, y).lineTo(x - 0.12 * s, y + 0.38 * s).lineTo(x + 0.55 * s, y - 0.4 * s)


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


def sparkle(c, x, y, r, colr, a, rot=0):
    if a <= 0.01 or r <= 0:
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
    c.drawPath(p, _rayp(x, y, r, colr, a))


def _rayp(x, y, r, colr, a):
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r, [col(colr, a), col(colr, 0)]))
    return p


def coin(c, x, y, r, rot=0, alpha=1.0):
    c.save()
    c.translate(x, y)
    c.scale(max(0.15, abs(math.cos(rot))), 1)
    c.drawCircle(0, 0, r, P("#E09B1B", alpha))
    c.drawCircle(0, -r * 0.06, r * 0.9, P("#FFD04A", alpha))
    c.drawCircle(0, -r * 0.06, r * 0.7, P("#E8A92A", alpha, stroke=r * 0.07))
    text(c, "RM", 0, -r * 0.06, r * 0.62, "#A8670A", "black", alpha=alpha)
    c.restore()


def layer(c, alpha):
    if alpha < 0.999:
        c.saveLayerAlpha(None, int(max(0, alpha) * 255))
        return True
    return False


# ------------------------------------------------------------------ the bottle
GOLD_STOPS = ["#7A561A", "#E9C873", "#B88C36", "#FFF0B3", "#C99D47", "#6E4C14"]
GOLD_POS = [0, 0.22, 0.42, 0.55, 0.75, 1]


def scales(c, x0, y0, x1, y1, r, colr, a):
    """Rows of snake scales (overlapping arcs)."""
    p = P(colr, a, stroke=max(1.5, r * 0.12))
    row = 0
    y = y0
    while y < y1 + r:
        x = x0 + (r if row % 2 else 0)
        while x < x1 + r:
            c.drawArc(skia.Rect.MakeXYWH(x - r, y - r, 2 * r, 2 * r), 10, 160, False, p)
            x += 2 * r
        y += r * 0.95
        row += 1


_bimg = np.asarray(Image.open(os.path.join(HERE, "botol_cutout.png")).convert("RGBA")).copy()
BOTTLE = skia.Image.fromarray(_bimg, colorType=skia.kRGBA_8888_ColorType)
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


def bottle(c, x, y, h, alpha=1.0, rot=0.0, shine=None, t=0.0, rim=GOLD):
    """The real bottle photo centred on (x, y), `h` tall, with a rim glow so the black glass
    reads on a dark background. `shine` 0..1 sweeps a glint across the glass."""
    if alpha <= 0.004 or h <= 2:
        return
    w = h * BOTTLE.width() / BOTTLE.height()
    rect = skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h)
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    lay = layer(c, alpha)
    c.drawOval(skia.Rect.MakeXYWH(-w * 0.62, h * 0.44, w * 1.24, h * 0.1), P("#000000", 0.6, blur=h * 0.03))
    # rim glow: blurred, tinted silhouette behind the bottle
    g = skia.Paint(AntiAlias=True)
    g.setColorFilter(skia.ColorFilters.Blend(col(rim, 0.85), skia.BlendMode.kSrcIn))
    g.setImageFilter(skia.ImageFilters.Blur(h * 0.03, h * 0.03))
    c.drawImageRect(BOTTLE, rect, SAMP, g)
    g2 = skia.Paint(AntiAlias=True)
    g2.setColorFilter(skia.ColorFilters.Blend(col(rim, 0.9), skia.BlendMode.kSrcIn))
    g2.setImageFilter(skia.ImageFilters.Blur(h * 0.004, h * 0.004))
    c.drawImageRect(BOTTLE, rect.makeOutset(h * 0.003, h * 0.003), SAMP, g2)
    # the bottle, plus a glint clipped to the glass
    c.saveLayer(rect.makeOutset(4, 4), None)
    c.drawImageRect(BOTTLE, rect, SAMP, skia.Paint(AntiAlias=True))
    top = skia.Paint(AntiAlias=True)
    top.setBlendMode(skia.BlendMode.kSrcATop)
    top.setShader(skia.GradientShader.MakeLinear([skia.Point(-w / 2, -h / 2), skia.Point(w / 2, h / 2)],
                                                 [col(rim, 0.22), col(rim, 0.0), col(rim, 0.18)], [0, 0.5, 1]))
    c.drawRect(rect, top)
    if shine is not None and 0 < shine < 1:
        sx = -w * 1.2 + w * 2.4 * eio(shine)
        gp = skia.Path().moveTo(sx - w * 0.1, -h * 0.55).lineTo(sx + w * 0.12, -h * 0.55) \
            .lineTo(sx - w * 0.28, h * 0.55).lineTo(sx - w * 0.5, h * 0.55).close()
        sp = P(WHITE, 0.5, blur=h * 0.015)
        sp.setBlendMode(skia.BlendMode.kSrcATop)
        c.drawPath(gp, sp)
    c.restore()
    if lay:
        c.restore()
    c.restore()


# ------------------------------------------------------------------ the cobra
def cobra(c, x, y, s, t, alpha=1.0, rise=1.0):
    """Stylised cobra rearing up behind the bottle; (x, y) is the centre of the hood."""
    if alpha <= 0.004 or rise <= 0:
        return
    c.save()
    c.translate(x, y + (1 - rise) * 600 * s)
    sway = math.sin(t * 1.6) * 3.5
    c.rotate(sway)
    c.scale(s * (0.6 + 0.4 * rise), s)
    lay = layer(c, alpha)
    # body coming up from below
    body = skia.Path().moveTo(0, 250)
    body.cubicTo(-30, 520, -330, 640, -260, 900)
    body.cubicTo(-200, 1100, 260, 1080, 330, 1300)
    c.drawPath(body, P("#000000", 0.5, stroke=200, blur=20))
    c.drawPath(body, P("#0B3A2B", stroke=170))
    c.drawPath(body, P("#145C44", stroke=120))
    c.drawPath(body, P("#2E8F6A", 0.6, stroke=30))
    # hood
    hood = skia.Path().moveTo(0, -330)
    hood.cubicTo(150, -330, 270, -200, 275, -40)
    hood.cubicTo(280, 110, 140, 230, 72, 300)
    hood.lineTo(-72, 300)
    hood.cubicTo(-140, 230, -280, 110, -275, -40)
    hood.cubicTo(-270, -200, -150, -330, 0, -330)
    hood.close()
    c.drawPath(hood, P("#000000", 0.55, blur=30))
    c.drawPath(hood, rad(0, -40, 320, ["#1E7A58", "#0E4A36", "#041D15"], [0, 0.6, 1]))
    c.save()
    c.clipPath(hood, doAntiAlias=True)
    scales(c, -300, -340, 300, 300, 26, "#7FE3BC", 0.18)
    c.restore()
    # spectacle mark
    for sg in (-1, 1):
        c.drawOval(skia.Rect.MakeXYWH(sg * 95 - 48, -70, 96, 64), P(GOLD, 0.85, stroke=10))
        c.drawOval(skia.Rect.MakeXYWH(sg * 95 - 18, -50, 36, 24), P(GOLD, 0.7))
    c.drawArc(skia.Rect.MakeXYWH(-120, -90, 240, 140), 200, 140, False, P(GOLD, 0.8, stroke=10))
    c.drawPath(hood, P(GOLD, 0.9, stroke=6))
    # head
    c.drawOval(skia.Rect.MakeXYWH(-95, -430, 190, 150), P("#0B3A2B"))
    c.drawOval(skia.Rect.MakeXYWH(-95, -430, 190, 150), P(GOLD, 0.9, stroke=5))
    blink = 1 - 0.9 * math.sin(math.pi * prog((t * 0.37) % 1.0, 0.0, 0.08))
    for sg in (-1, 1):
        ex, ey = sg * 46, -372
        c.drawCircle(ex, ey, 26, P(YELLOW, 0.8, blur=14))
        c.drawOval(skia.Rect.MakeXYWH(ex - 18, ey - 15 * blink, 36, 30 * blink), P(YELLOW))
        c.drawOval(skia.Rect.MakeXYWH(ex - 4, ey - 13 * blink, 8, 26 * blink), P(INK))
    # tongue flicks
    ph = (t * 0.6) % 1.0
    if ph < 0.22:
        k = math.sin(math.pi * ph / 0.22)
        L = 110 * k
        c.drawLine(0, -282, 0, -282 + L, P("#E0253A", stroke=8))
        c.drawLine(0, -282 + L, -16, -282 + L + 28 * k, P("#E0253A", stroke=6))
        c.drawLine(0, -282 + L, 16, -282 + L + 28 * k, P("#E0253A", stroke=6))
    if lay:
        c.restore()
    c.restore()


# ------------------------------------------------------------------ ingredient icons (drawn in a ~100 px radius)
def leaf_path(L, Wd):
    p = skia.Path().moveTo(0, 0)
    p.cubicTo(Wd, -L * 0.25, Wd * 0.8, -L * 0.8, 0, -L)
    p.cubicTo(-Wd * 0.8, -L * 0.8, -Wd, -L * 0.25, 0, 0)
    p.close()
    return p


def ic_ginger(c, r):
    base, edge = "#E8BE73", "#9B6A2C"
    blobs = [(-0.15, 0.12, 0.62, 0.34, -12), (0.38, -0.22, 0.26, 0.4, 25), (-0.55, -0.22, 0.24, 0.36, -30),
             (0.52, 0.3, 0.3, 0.22, 10), (0.02, -0.3, 0.2, 0.3, 5)]
    for bx, by, rx, ry, a in blobs:
        c.save()
        c.translate(bx * r, by * r)
        c.rotate(a)
        c.drawOval(skia.Rect.MakeXYWH(-rx * r, -ry * r, 2 * rx * r, 2 * ry * r), P(edge, stroke=r * 0.09))
        c.restore()
    for bx, by, rx, ry, a in blobs:
        c.save()
        c.translate(bx * r, by * r)
        c.rotate(a)
        c.drawOval(skia.Rect.MakeXYWH(-rx * r, -ry * r, 2 * rx * r, 2 * ry * r), P(base))
        c.drawOval(skia.Rect.MakeXYWH(-rx * r * 0.6, -ry * r * 0.75, rx * r, ry * r * 0.6), P(WHITE, 0.25))
        c.restore()
    for k in (-0.45, -0.05, 0.3):
        c.drawArc(skia.Rect.MakeXYWH(k * r, -0.05 * r, 0.22 * r, 0.4 * r), 280, 120, False,
                  P(edge, 0.8, stroke=r * 0.04))


def ic_bergamot(c, r):
    c.drawCircle(0, 0, r * 0.86, P("#6FA830"))
    c.drawCircle(0, 0, r * 0.76, P("#F4F7C8"))
    c.drawCircle(0, 0, r * 0.68, P("#D7E84E"))
    for i in range(9):
        a = math.radians(i * 40 + 10)
        c.drawLine(0, 0, math.cos(a) * r * 0.68, math.sin(a) * r * 0.68, P("#F8FBD8", stroke=r * 0.06))
    c.drawCircle(0, 0, r * 0.1, P("#F8FBD8"))
    c.drawArc(skia.Rect.MakeXYWH(-r * 0.55, -r * 0.55, r * 1.1, r * 1.1), 200, 60, False, P(WHITE, 0.6, stroke=r * 0.05))


def ic_tangerine(c, r):
    c.drawCircle(0, r * 0.1, r * 0.74, rad(-r * 0.25, -r * 0.15, r * 1.1, ["#FFB547", "#FF8A00", "#D45A00"], [0, 0.55, 1]))
    for i in range(14):
        a = i * 2.39
        c.drawCircle(math.cos(a) * r * 0.45 * (i % 3 + 1) / 3, r * 0.1 + math.sin(a) * r * 0.45 * (i % 3 + 1) / 3,
                     r * 0.025, P("#C65200", 0.5))
    c.drawOval(skia.Rect.MakeXYWH(-r * 0.42, -r * 0.35, r * 0.28, r * 0.18), P(WHITE, 0.5))
    c.drawLine(0, -r * 0.58, r * 0.04, -r * 0.76, P("#5B3A1A", stroke=r * 0.07))
    c.save()
    c.translate(r * 0.05, -r * 0.66)
    c.rotate(55)
    c.drawPath(leaf_path(r * 0.55, r * 0.24), P("#2FA34E"))
    c.drawLine(0, 0, 0, -r * 0.5, P("#8BE08F", stroke=r * 0.03))
    c.restore()


def ic_tea(c, r):
    for ang, sc, colr in ((-38, 0.85, "#1F8A45"), (22, 1.0, "#33B35E")):
        c.save()
        c.translate(0, r * 0.75)
        c.rotate(ang)
        lp = leaf_path(r * 1.45 * sc, r * 0.5 * sc)
        c.drawPath(lp, P(colr))
        c.drawLine(0, 0, 0, -r * 1.35 * sc, P("#B6F2C2", 0.8, stroke=r * 0.04))
        for k in range(1, 5):
            yy = -r * 1.4 * sc * k / 5.5
            for sg in (-1, 1):
                c.drawLine(0, yy, sg * r * 0.3 * sc, yy - r * 0.18 * sc, P("#B6F2C2", 0.6, stroke=r * 0.025))
        c.restore()


def ic_neroli(c, r, t=0.0):
    c.save()
    c.rotate(t * 12)
    for i in range(5):
        c.save()
        c.rotate(i * 72)
        c.drawOval(skia.Rect.MakeXYWH(-r * 0.26, -r * 0.88, r * 0.52, r * 0.78), P("#000000", 0.18, blur=r * 0.06))
        c.drawOval(skia.Rect.MakeXYWH(-r * 0.25, -r * 0.86, r * 0.5, r * 0.76),
                   lin(0, -r * 0.86, 0, -r * 0.1, ["#FFFFFF", "#F3EEDC"]))
        c.drawLine(0, -r * 0.2, 0, -r * 0.7, P("#E2DAC0", stroke=r * 0.03))
        c.restore()
    c.restore()
    for i in range(10):
        a = math.radians(i * 36)
        c.drawLine(0, 0, math.cos(a) * r * 0.3, math.sin(a) * r * 0.3, P("#D9B43A", stroke=r * 0.025))
        c.drawCircle(math.cos(a) * r * 0.3, math.sin(a) * r * 0.3, r * 0.04, P("#B8860B"))
    c.drawCircle(0, 0, r * 0.15, P("#C9E36B"))


def ic_cinnamon(c, r):
    for dx, ang in ((-0.18, -28), (0.2, -18)):
        c.save()
        c.translate(dx * r, 0)
        c.rotate(ang)
        L, Wd = r * 1.6, r * 0.3
        rrect(c, -L / 2, -Wd / 2, L, Wd, Wd * 0.4, P("#8E4A1E"))
        rrect(c, -L / 2, -Wd / 2, L, Wd * 0.35, Wd * 0.2, P("#B8682F"))
        for k in range(1, 5):
            xx = -L / 2 + L * k / 5
            c.drawLine(xx, -Wd / 2 + 3, xx + 6, Wd / 2 - 3, P("#5E2E10", 0.6, stroke=r * 0.025))
        c.drawOval(skia.Rect.MakeXYWH(L / 2 - Wd * 0.4, -Wd / 2, Wd * 0.8, Wd), P("#C77C3F"))
        c.drawArc(skia.Rect.MakeXYWH(L / 2 - Wd * 0.25, -Wd * 0.3, Wd * 0.5, Wd * 0.6), 0, 300, False,
                  P("#5E2E10", stroke=r * 0.03))
        c.restore()


def ic_musk(c, r, t=0.0):
    puffs = [(-0.45, 0.15, 0.36), (0.0, -0.1, 0.46), (0.45, 0.12, 0.38), (-0.15, 0.3, 0.34), (0.22, 0.32, 0.32)]
    for px, py, pr in puffs:
        c.drawCircle(px * r, py * r + r * 0.05, pr * r, P("#9FB7C8", 0.5, blur=r * 0.05))
    for px, py, pr in puffs:
        c.drawCircle(px * r, py * r, pr * r, rad(px * r - pr * r * 0.3, py * r - pr * r * 0.3, pr * r * 1.3,
                                                 ["#FFFFFF", "#E4EDF4"]))
    for i, (sx, sy) in enumerate(((-0.62, -0.5), (0.6, -0.45), (0.15, -0.72))):
        sparkle(c, sx * r, sy * r, r * (0.12 + 0.05 * math.sin(t * 5 + i * 2)), GOLD_L, 0.9, t * 40)


def ic_wood(c, r):
    c.drawCircle(0, 0, r * 0.86, P("#4E2E12"))
    c.drawCircle(0, 0, r * 0.76, rad(0, 0, r * 0.76, ["#E0A866", "#C98B4E", "#B57638"], [0, 0.6, 1]))
    for k in (0.62, 0.47, 0.32, 0.18):
        c.drawCircle(r * 0.03, r * 0.02, r * k, P("#8E5A2B", 0.75, stroke=r * 0.035))
    c.drawLine(r * 0.05, r * 0.05, r * 0.55, -r * 0.35, P("#5E3A1A", stroke=r * 0.04))


def ic_amber(c, r, t=0.0):
    soft_circle(c, 0, 0, r * 1.2, "#FFB300", 0.45 + 0.15 * math.sin(t * 4))
    pts = [(math.cos(math.radians(90 + i * 60)) * r * 0.8, math.sin(math.radians(90 + i * 60)) * r * 0.8)
           for i in range(6)]
    hexp = skia.Path().moveTo(*pts[0])
    for p_ in pts[1:]:
        hexp.lineTo(*p_)
    hexp.close()
    c.drawPath(hexp, lin(-r, -r, r, r, ["#FFD36B", "#FF9F0A", "#C25400"], [0, 0.5, 1]))
    inner = [(x * 0.5, y * 0.5) for x, y in pts]
    for (x0, y0), (x1, y1) in zip(pts, inner):
        c.drawLine(x0, y0, x1, y1, P("#FFE9A8", 0.7, stroke=r * 0.03))
    ip = skia.Path().moveTo(*inner[0])
    for p_ in inner[1:]:
        ip.lineTo(*p_)
    ip.close()
    c.drawPath(ip, P("#FFE9A8", 0.35))
    c.drawPath(ip, P("#FFE9A8", 0.8, stroke=r * 0.03))
    c.drawPath(hexp, P("#7A3500", 0.8, stroke=r * 0.04))


ICONS = {"ginger": ic_ginger, "bergamot": ic_bergamot, "tangerine": ic_tangerine, "tea": ic_tea,
         "neroli": ic_neroli, "cinnamon": ic_cinnamon, "musk": ic_musk, "wood": ic_wood, "amber": ic_amber}


def badge(c, kind, label, x, y, r, s, t, glow="#19B37E", hot=0.0):
    """Ingredient medallion: dark disc, gold ring, icon, label underneath."""
    if s <= 0.003:
        return
    c.save()
    c.translate(x, y + math.sin(t * 2.2 + x * 0.01) * 6)
    c.scale(s, s)
    soft_circle(c, 0, 0, r * 1.7, glow, 0.35 + 0.35 * hot)
    c.drawCircle(0, r * 0.08, r * 1.02, P("#000000", 0.5, blur=14))
    c.drawCircle(0, 0, r, rad(0, -r * 0.3, r * 1.2, ["#123A2D", "#061812"]))
    c.drawCircle(0, 0, r, P(GOLD, 1, stroke=7))
    c.drawCircle(0, 0, r - 12, P(GOLD, 0.35, stroke=2))
    c.save()
    c.scale(1 + 0.12 * hot, 1 + 0.12 * hot)
    fn = ICONS[kind]
    if kind in ("neroli", "musk", "amber"):
        fn(c, r * 0.62, t)
    else:
        fn(c, r * 0.62)
    c.restore()
    text(c, label, 0, r + 52, 44, WHITE, "black", stroke=9, shadow=1)
    c.restore()


# ------------------------------------------------------------------ captions
def build_chunks(words):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        brk = (nxt is None or w.get("br") or len(cur) >= 3 or w["w"][-1] in ".,?!…" or nxt["s"] - w["e"] > 0.3
               or len(txt) + len(nxt["w"]) > 17)
        if brk:
            chunks.append(cur)
            cur = []
    out = []
    for i, ch in enumerate(chunks):
        s = ch[0]["s"] - 0.06
        e = ch[-1]["e"] + 0.45
        if i + 1 < len(chunks):
            if chunks[i + 1][0]["s"] - ch[-1]["e"] < 0.8:
                e = min(e, chunks[i + 1][0]["s"] - 0.06)
            e = max(e, ch[-1]["e"])
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)
CAP_Y = 1520


def clean(w):
    return w.strip(".,?!…").upper()


def draw_captions(c, t):
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        size = 70
        f = font("black", size)
        gap = 22
        widths = [f.measureText(clean(w["w"])) for w in ch]
        act = [w["s"] - 0.03 <= t < w["e"] + 0.02 for w in ch]
        scs = [1.0 + 0.14 * eob(prog(t, w["s"] - 0.03, 0.18)) if a else 1.0 for w, a in zip(ch, act)]
        total = sum(wd * sc for wd, sc in zip(widths, scs)) + gap * (len(ch) - 1)
        k = min(1.0, 940 / total)
        a_in = eo(prog(t, s, 0.12))
        a_out = 1 - prog(t, e - 0.1, 0.1)
        y = CAP_Y + (1 - a_in) * 30
        bk = k * (0.9 + 0.1 * eob(prog(t, s, 0.25)))
        c.save()
        c.translate(CX, y)
        c.scale(bk, bk)
        c.translate(-CX, -y)
        x = CX - total / 2
        for w, wd, sc, active in zip(ch, widths, scs, act):
            spoken = t >= w["s"] - 0.03
            colr = GOLD if active else (WHITE if spoken else "#B9CFC6")
            text(c, clean(w["w"]), x + wd * sc / 2, y, size, colr, "black", stroke=13, shadow=1,
                 alpha=a_in * a_out * (1 if spoken else 0.75), scale=sc)
            x += wd * sc + gap
        c.restore()


# ------------------------------------------------------------------ background
PALETTE = [  # time, top, bottom, glow
    (0.0, "#2A0E12", "#0A0405", "#FF6A3D"),        # hook: hot, "expensive"
    (T_REVEAL, "#04261C", "#010A07", "#19B37E"),   # emerald reveal
    (T_TOP, "#2B2208", "#0B0802", "#FFB547"),      # citrus
    (T_HEART, "#0C2A14", "#030A05", "#7BD389"),    # green tea / neroli
    (T_BASE, "#2A170A", "#0A0503", "#E09A4A"),     # amber, wood
    (T_USE, "#2E1606", "#0B0502", "#FF9A1F"),      # hot weather
    (T_LONG, "#04261C", "#010A07", "#19B37E"),
    (T_CTA, "#05301F", "#010B07", "#E8C46A"),
]


def palette(t):
    cur = [hx(x) for x in PALETTE[0][1:]]
    for k in PALETTE[1:]:
        if t >= k[0]:
            f = eio(prog(t, k[0], 0.7))
            cur = [mix(cur[i], k[1 + i], f) for i in range(3)]
    return cur


PARTS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(4, 22), _rng.uniform(0.05, 0.25),
          _rng.uniform(15, 60), _rng.uniform(0, 6.28)) for _ in range(40)]


def draw_bg(c, t):
    top, bot, glow = palette(t)
    c.drawRect(skia.Rect.MakeWH(W, H), lin(0, 0, 0, H, [top, bot]))
    e = env(t)
    soft_circle(c, CX, 720, 780 + 120 * e, glow, 0.24 + 0.22 * e)
    for x, y, r, a, sp, ph in PARTS:   # rising scent particles
        yy = (y - t * sp) % (H + 100) - 50
        xx = x + math.sin(t * 0.6 + ph) * 36
        soft_circle(c, xx, yy, r * (1 + 0.4 * e), glow, a * (0.7 + 0.6 * e))
        if r < 7:
            sparkle(c, xx, yy, r * 1.6, GOLD_L, a * 1.6, t * 30 + ph * 50)


def draw_overlay(c, t, frame):
    c.drawRect(skia.Rect.MakeWH(W, H), _vignette())
    g = skia.Paint()
    g.setAlphaf(0.06)
    g.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(GRAIN[frame % len(GRAIN)], skia.Rect.MakeWH(W, H), skia.SamplingOptions(), g)
    for tf in FLASHES:
        a = 0.5 * decay(t, tf, 14) if t >= tf else 0
        if a > 0.01:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, a))


def _vignette():
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.45), H * 0.72,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.6)],
                                               [0, 0.55, 1]))
    return p


# beats (also used by sound.py through `events()`)
B_X = at("mahal") + 0.15            # price tag crossed out
B_COINS = at("mampu")               # cheap: coins drop
B_HAWAS = at("hawas")               # title slams in
B_RASASI = at("rasasi")
B_LONG10 = at("sepuluh")
B_DM = at("dm")

FLASHES = [B_HAWAS, T_TOP, T_HEART, T_BASE, B_LONG10 + 0.35, T_CTA]
IMPACTS = [(B_X, 22), (B_HAWAS, 30), (B_LONG10 + 0.35, 24), (T_CTA + 0.05, 14)]


def camera(t):
    dx = dy = z = 0.0
    for ti, amp in IMPACTS:
        if t >= ti:
            k = math.exp(-(t - ti) * 9)
            dx += amp * k * math.sin((t - ti) * 73)
            dy += amp * k * math.cos((t - ti) * 57)
            z += 0.045 * (amp / 25) * math.exp(-(t - ti) * 6)
    z += 0.01 * env(t)
    return dx, dy, 1 + z


# ------------------------------------------------------------------ scenes
def price_tag(c, x, y, s, label, rot, alpha=1.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    lay = layer(c, alpha)
    tag = skia.Path().moveTo(-230, -95).lineTo(170, -95).lineTo(260, 0).lineTo(170, 95).lineTo(-230, 95).close()
    c.drawPath(tag, P("#000000", 0.5, blur=18))
    c.drawPath(tag, lin(-230, 0, 260, 0, GOLD_STOPS, GOLD_POS))
    c.drawPath(tag, P("#3B2706", stroke=5))
    c.drawCircle(175, 0, 20, P("#2A0E12"))
    c.drawLine(175, 0, 330, -120, P("#E8E2D0", stroke=6))
    text(c, label, -30, 0, 100, "#2A1A04", "anton")
    if lay:
        c.restore()
    c.restore()


def s_hook(c, t):  # "Nak bau wangi macam minyak wangi mahal… tapi harga mampu milik?"
    e = env(t)
    rays(c, CX, 760, 16, 1300, t * 25, "#FF6A3D", 0.22 * eo(prog(t, 0, 0.4)))
    # floating "luxury" bottles silhouettes behind
    for i, (bx, by, bs) in enumerate(((220, 600, 0.5), (860, 560, 0.45), (540, 470, 0.6))):
        k = pop(t, 0.1 + i * 0.15, 0.5)
        bottle(c, bx, by + math.sin(t * 2 + i) * 12, 520 * bs * k, alpha=0.35 if i < 2 else 0.0, rot=(i - 1) * 8)
    if t >= B_COINS:  # coins rain down behind the words
        rng = np.random.default_rng(3)
        for i in range(14):
            x0 = rng.uniform(140, 940)
            d0 = rng.uniform(0, 0.6)
            tt_ = t - B_COINS - d0
            if tt_ < 0:
                continue
            y0 = -80 + 1500 * tt_ ** 2 * 0.8
            yy = min(y0, 1120 + rng.uniform(-30, 40))
            coin(c, x0, yy, 52, rot=tt_ * 9 if y0 < 1120 else 0)
    text(c, "BAU WANGI", CX, 250, 76, WHITE, "black", stroke=12, shadow=1, scale=pop(t, at("wangi") - 0.05, 0.35))
    text(c, "MACAM MAHAL?", CX, 365, 132, "#FF8A5B", "anton", stroke=14, shadow=1,
         scale=pop(t, at("minyak") - 0.05, 0.4), glow="#FF3D00")
    # price tag drops in, gets crossed out
    k = pop(t, at("macam"), 0.5)
    tag_out = eo(prog(t, B_COINS + 0.5, 0.4))
    if k > 0:
        price_tag(c, CX - 10, 760 - (1 - min(1, k)) * 250 + tag_out * 120, k * (1 - 0.35 * tag_out),
                  "RM 1,000+", -8 + 4 * math.sin(t * 3), alpha=1 - 0.6 * tag_out)
        if t >= B_X:
            f = eo(prog(t, B_X, 0.2))
            f2 = eo(prog(t, B_X + 0.15, 0.2))
            cy = 760 + tag_out * 120
            c.drawLine(CX - 260, cy - 140, CX - 260 + 520 * f, cy - 140 + 280 * f, P(RED, stroke=30))
            if f2 > 0:
                c.drawLine(CX + 260, cy - 140, CX + 260 - 520 * f2, cy - 140 + 280 * f2, P(RED, stroke=30))
    # cheap: coins rain + "MAMPU MILIK" stamp
    if t >= B_COINS:
        sc = pop(t, B_COINS + 0.1, 0.4)
        c.save()
        c.translate(CX, 1000)
        c.rotate(-6)
        c.scale(sc, sc)
        rrect(c, -360, -95, 720, 190, 30, P("#000000", 0.5, blur=16))
        rrect(c, -360, -100, 720, 190, 30, P(EMER))
        rrect(c, -360, -100, 720, 190, 30, P(WHITE, stroke=8))
        text(c, "MAMPU MILIK!", 0, -5, 120, WHITE, "anton", stroke=0)
        c.restore()


def s_reveal(c, t):  # "Kenalkan, Hawas Kobra, dari Rasasi."
    t0 = T_REVEAL
    rays(c, CX, 760, 22, 1400, t * 18, EMER, 0.35 * eo(prog(t, t0, 0.5)))
    rays(c, CX, 760, 12, 1100, -t * 12, GOLD, 0.18 * eo(prog(t, t0, 0.5)), width=0.25)
    cobra(c, CX, 700, 1.02, t, alpha=0.97, rise=eo(prog(t, t0 + 0.05, 0.9)))
    rise = eo(prog(t, t0, 0.7))
    soft_circle(c, CX, 1290, 360, GOLD, 0.3 * rise)
    bottle(c, CX, 1015 + (1 - rise) * 700, 630, rot=(1 - rise) * -12, shine=prog(t, B_HAWAS + 0.1, 0.9), t=t)
    text(c, "KENALKAN", CX, 130, 54, "#BFEFD9", "black", stroke=10, shadow=1, scale=pop(t, t0 + 0.1, 0.35))
    gold_text(c, "HAWAS KOBRA", CX, 235, 135, scale=pop(t, B_HAWAS, 0.45) * (1 + 0.05 * decay(t, B_HAWAS, 5)))
    if t >= B_RASASI - 0.05:
        k = eo(prog(t, B_RASASI - 0.05, 0.4))
        y = 1395
        c.drawLine(CX - 280 * k, y, CX - 140 * k, y, P(GOLD, stroke=4))
        c.drawLine(CX + 140 * k, y, CX + 280 * k, y, P(GOLD, stroke=4))
        text(c, "by RASASI", CX, y, 54, WHITE, "xb", stroke=8, alpha=k, scale=0.9 + 0.1 * k)


def notes_scene(c, t, t0, title, sub, items, glow):
    """Bottle on top, title, then three ingredient badges popping in on their words."""
    e = env(t)
    k0 = eo(prog(t, t0, 0.45))
    rays(c, CX, 600, 16, 1000, t * 14, glow, 0.2 * k0)
    bottle(c, CX, 640 + math.sin(t * 1.7) * 10, 560 * (0.85 + 0.15 * k0), shine=prog(t, t0 + 0.2, 1.0), t=t)
    text(c, sub, CX, 165, 46, "#E9E3CF", "black", stroke=9, shadow=1, scale=pop(t, t0, 0.35))
    gold_text(c, title, CX, 260, 118, scale=pop(t, t0 + 0.08, 0.4))
    xs = [190, CX, 890]
    for i, (kind, label, word, n) in enumerate(items):
        tw0 = at(word, n) - 0.08
        s = pop(t, tw0, 0.42)
        hot = decay(t, tw0, 3.0)
        y = 1170 + (1 - min(1, s)) * 60
        if s > 0:
            # a scent trail from the bottle to the badge
            f = eo(prog(t, tw0, 0.35))
            path = skia.Path().moveTo(CX, 720)
            path.cubicTo(CX, 900, xs[i], 900, xs[i], y - 120)
            c.drawPath(partial(path, f), P(glow, 0.35 * (1 - 0.6 * prog(t, tw0 + 0.6, 0.6)), stroke=6))
        badge(c, kind, label, xs[i], y, 118, s, t, glow=glow, hot=hot)
        for j in range(5):
            if t >= tw0 and t < tw0 + 0.7:
                p = prog(t, tw0, 0.7)
                a = math.radians(j * 72 + i * 30)
                sparkle(c, xs[i] + math.cos(a) * (120 + 90 * eo(p)), y + math.sin(a) * (120 + 90 * eo(p)),
                        18 * (1 - p), GOLD_L, 1 - p, t * 90)


def s_top(c, t):  # "Bukaan dia segar. Halia, bergamot, dan tangerine."
    notes_scene(c, t, T_TOP, "SEGAR!", "TOP NOTES",
                [("ginger", "HALIA", "halia", 1), ("bergamot", "BERGAMOT", "bergamot", 1),
                 ("tangerine", "TANGERINE", "tangerine", 1)], "#FFB547")


def s_heart(c, t):  # "Lepas tu, teh hijau, neroli, dan sikit kayu manis."
    notes_scene(c, t, T_HEART, "LEMBUT", "HEART NOTES",
                [("tea", "TEH HIJAU", "teh", 1), ("neroli", "NEROLI", "neroli", 1),
                 ("cinnamon", "KAYU MANIS", "kayu", 1)], "#7BD389")


def s_base(c, t):  # "Dasarnya musk, kayu, dan amber. Bersih, kemas, tak pening."
    t_ok = at("bersih") - 0.1
    move = eo(prog(t, t_ok, 0.45))
    c.save()
    lay = layer(c, 1 - move)
    notes_scene(c, t, T_BASE, "MEWAH", "BASE NOTES",
                [("musk", "MUSK", "musk", 1), ("wood", "KAYU", "kayu", 2), ("amber", "AMBER", "amber", 1)],
                "#E09A4A")
    if lay:
        c.restore()
    c.restore()
    if move <= 0:
        return
    # three ticks: bersih, kemas, tak pening
    bottle(c, 300, 760, 640 * move, t=t, rot=-4, shine=prog(t, t_ok + 0.2, 0.9))
    for i, (label, word) in enumerate((("BERSIH", "bersih"), ("KEMAS", "kemas"), ("TAK PENING", "pening"))):
        tw0 = at(word) - 0.08
        k = eo(prog(t, tw0, 0.35))
        if k <= 0:
            continue
        y = 520 + i * 200
        x = 690 + (1 - k) * 500
        c.drawCircle(x - 120, y, 62, P("#000000", 0.4, blur=10))
        c.drawCircle(x - 120, y, 58, P(EMER))
        c.drawPath(partial(check_path(x - 120, y, 64), eo(prog(t, tw0 + 0.12, 0.25))), P(WHITE, stroke=14))
        text(c, label, x - 40, y, 84 if i < 2 else 70, WHITE, "anton", stroke=10, shadow=1, align="l",
             scale=1 + 0.08 * decay(t, tw0, 6))


def sun(c, x, y, r, t, a=1.0):
    rays(c, x, y, 14, r * 3.0, t * 30, "#FFC23D", 0.45 * a)
    soft_circle(c, x, y, r * 2.2, "#FF9A1F", 0.5 * a)
    c.drawCircle(x, y, r, rad(x - r * 0.3, y - r * 0.3, r * 1.3, ["#FFF3B0", "#FFC23D", "#FF8A00"], [0, 0.5, 1], a))


def thermometer(c, x, y, s, lvl):
    rrect(c, x - 26 * s, y - 220 * s, 52 * s, 260 * s, 26 * s, P(WHITE, 0.95))
    c.drawCircle(x, y + 60 * s, 50 * s, P(WHITE, 0.95))
    c.drawCircle(x, y + 60 * s, 36 * s, P(RED))
    hh = 230 * s * lvl
    rrect(c, x - 13 * s, y + 40 * s - hh, 26 * s, hh + 20 * s, 13 * s, P(RED))
    for k in range(5):
        yy = y - 180 * s + k * 42 * s
        c.drawLine(x + 30 * s, yy, x + 50 * s, yy, P(WHITE, 0.8, stroke=5 * s))


def ic_briefcase(c, s):
    rrect(c, -70 * s, -45 * s, 140 * s, 100 * s, 16 * s, P("#7A4A22"))
    rrect(c, -70 * s, -45 * s, 140 * s, 40 * s, 16 * s, P("#9A6232"))
    rrect(c, -28 * s, -72 * s, 56 * s, 34 * s, 10 * s, P("#7A4A22", stroke=10 * s))
    rrect(c, -14 * s, -14 * s, 28 * s, 22 * s, 5 * s, P(GOLD))


def ic_book(c, s):
    for sg, colr in ((-1, "#3F8CFF"), (1, "#2F6FD6")):
        pth = skia.Path().moveTo(0, -40 * s).lineTo(sg * 75 * s, -55 * s).lineTo(sg * 75 * s, 50 * s) \
            .lineTo(0, 62 * s).close()
        c.drawPath(pth, P(colr))
        pth2 = skia.Path().moveTo(0, -32 * s).lineTo(sg * 64 * s, -45 * s).lineTo(sg * 64 * s, 40 * s) \
            .lineTo(0, 52 * s).close()
        c.drawPath(pth2, P("#F4F1E6"))
        for k in range(3):
            yy = -22 * s + k * 20 * s
            c.drawLine(sg * 12 * s, yy, sg * 52 * s, yy - 8 * s, P("#A9B4C4", stroke=4 * s))


def ic_heart(c, s, t):
    b = 1 + 0.08 * math.sin(t * 9)
    c.drawPath(heart_path(0, 0, 78 * s * b), P("#FF4D7A"))
    c.drawCircle(-24 * s, -26 * s, 12 * s, P(WHITE, 0.6))


def s_use(c, t):  # "Sesuai untuk cuaca panas. Ke pejabat, ke kelas, atau dating."
    t0 = T_USE
    t_panas = at("panas") - 0.1
    sun(c, 880, 250, 105 * pop(t, t0, 0.5), t)
    thermometer(c, 150, 540, 1.0 * pop(t, t0 + 0.1, 0.4), 0.35 + 0.6 * eo(prog(t, t_panas, 0.6)))
    text(c, "CUACA", 530, 390, 70, WHITE, "black", stroke=10, shadow=1, scale=pop(t, at("cuaca") - 0.08, 0.35))
    text(c, "PANAS?", 530, 500, 130, "#FFB547", "anton", stroke=14, shadow=1, scale=pop(t, t_panas, 0.4),
         glow="#FF5A00")
    text(c, "TETAP SEGAR", 530, 625, 60, "#BFF5DE", "black", stroke=10, shadow=1,
         scale=pop(t, t_panas + 0.45, 0.35))
    cards = [("PEJABAT", "pejabat", ic_briefcase), ("KELAS", "kelas", ic_book), ("DATING", "dating", ic_heart)]
    for i, (label, word, fn) in enumerate(cards):
        tw0 = at(word) - 0.1
        s = pop(t, tw0, 0.42)
        if s <= 0:
            continue
        x = 190 + i * 350
        y = 1040
        c.save()
        c.translate(x, y + math.sin(t * 2.4 + i) * 6)
        c.scale(s, s)
        c.rotate((i - 1) * 4)
        rrect(c, -150, -170, 300, 340, 40, P("#000000", 0.45, blur=16))
        rrect(c, -150, -180, 300, 340, 40, lin(0, -180, 0, 160, ["#0F4D39", "#062A1F"]))
        rrect(c, -150, -180, 300, 340, 40, P(GOLD, stroke=6))
        c.save()
        c.translate(0, -50)
        c.scale(1.2 + 0.15 * decay(t, tw0, 4), 1.2 + 0.15 * decay(t, tw0, 4))
        if fn is ic_heart:
            fn(c, 1.0, t)
        else:
            fn(c, 1.0)
        c.restore()
        text(c, label, 0, 95, 54, WHITE, "anton")
        c.restore()


def s_long(c, t):  # "Ramai kata, tahan sampai sepuluh jam!"
    t0 = T_LONG
    t_fill = at("tahan") - 0.05
    t_done = B_LONG10 + 0.35
    e = env(t)
    k0 = eo(prog(t, t0, 0.4))
    rays(c, CX, 760, 20, 1200, t * 22, EMER, (0.2 + 0.3 * decay(t, t_done, 1.5)) * k0)
    cx, cy, R = CX, 760, 330
    s = pop(t, t0, 0.45)
    c.save()
    c.translate(cx, cy)
    c.scale(s, s)
    c.drawCircle(0, 10, R + 40, P("#000000", 0.5, blur=30))
    c.drawCircle(0, 0, R + 34, rad(0, -100, R + 60, ["#0F4D39", "#03140E"]))
    c.drawCircle(0, 0, R, P("#FFFFFF", 0.08, stroke=46, cap=False))
    f = eio(prog(t, t_fill, t_done - t_fill))
    arc = skia.Path()
    arc.addArc(skia.Rect.MakeXYWH(-R, -R, 2 * R, 2 * R), -90, 360 * f)
    pg = skia.Paint(AntiAlias=True)
    pg.setStyle(skia.Paint.kStroke_Style)
    pg.setStrokeWidth(46)
    pg.setStrokeCap(skia.Paint.kRound_Cap)
    pg.setShader(skia.GradientShader.MakeSweep(0, 0, [col(EMER), col(GOLD), col("#FFF1B8"), col(EMER)]))
    c.drawPath(arc, P(GOLD, 0.6, stroke=60, blur=18))
    c.drawPath(arc, pg)
    for i in range(12):
        a = math.radians(i * 30 - 90)
        c.drawLine(math.cos(a) * (R - 70), math.sin(a) * (R - 70), math.cos(a) * (R - 50), math.sin(a) * (R - 50),
                   P(WHITE, 0.6, stroke=6))
    hours = int(round(10 * f))
    gold_text(c, str(hours), 0, -30, 250 * (1 + 0.12 * decay(t, t_done, 5)), stroke=12)
    text(c, "JAM", 0, 135, 80, WHITE, "anton", stroke=10, shadow=1)
    # spinning clock hand
    ha = math.radians(-90 + 360 * f * 10)
    c.drawLine(0, 0, math.cos(ha) * (R - 90), math.sin(ha) * (R - 90), P(GOLD, 0.35, stroke=10))
    c.restore()
    if t >= t_done:
        for i in range(10):
            p = prog(t, t_done, 0.9)
            a = math.radians(i * 36 + 10)
            sparkle(c, cx + math.cos(a) * (R + 60 + 200 * eo(p)), cy + math.sin(a) * (R + 60 + 200 * eo(p)),
                    30 * (1 - p), GOLD_L, 1 - p, t * 80)
    text(c, "RAMAI KATA", CX, 230, 64, "#BFEFD9", "black", stroke=10, shadow=1, scale=pop(t, t0 + 0.05, 0.35))
    gold_text(c, "TAHAN LAMA!", CX, 1240, 130, scale=pop(t, t_done, 0.45))


def button(c, x, y, w, h, label, bg, fg, icon, s, tap_t, t):
    if s <= 0:
        return
    press = 1 - 0.07 * math.sin(math.pi * prog(t, tap_t, 0.25))
    c.save()
    c.translate(x, y)
    c.scale(s * press, s * press)
    rrect(c, -w / 2, -h / 2 + 8, w, h, h / 2, P("#000000", 0.4, blur=14))
    rrect(c, -w / 2, -h / 2, w, h, h / 2, P(bg) if isinstance(bg, str) else bg)
    ix = -w / 2 + h * 0.62
    if icon == "chat":
        rrect(c, ix - 34, -28, 68, 50, 16, P(fg))
        c.drawPath(skia.Path().moveTo(ix - 18, 18).lineTo(ix - 26, 36).lineTo(ix + 2, 20).close(), P(fg))
        for k in (-1, 0, 1):
            c.drawCircle(ix + k * 16, -3, 5, P(GOLD))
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


def s_cta(c, t):  # "Nak cuba? DM saya sekarang."
    t0 = T_CTA
    e = env(t)
    rays(c, CX, 600, 20, 1100, t * 18, GOLD, 0.3 + 0.15 * e)
    cobra(c, CX, 420, 0.75, t, alpha=0.6, rise=eo(prog(t, t0, 0.8)))
    bottle(c, CX, 640, 680 * pop(t, t0, 0.45) * (1 + 0.012 * math.sin(t * 2)), shine=prog(t, t0 + 0.4, 1.0), t=t)
    gold_text(c, "NAK CUBA?", CX, 190, 120, scale=pop(t, t0 + 0.05, 0.4))
    gold_bg = lin(-380, 0, 380, 0, GOLD_STOPS, GOLD_POS)
    button(c, CX, 1110, 760, 130, "DM SAYA", gold_bg, INK, "chat", pop(t, B_DM - 0.05, 0.4), B_DM + 0.35, t)
    t_link = at("sekarang")
    button(c, CX, 1270, 760, 130, "LINK DI BIO", WHITE, INK, "link", pop(t, t_link, 0.4), t_link + 0.45, t)


SCENES = [
    (0.0, T_REVEAL, s_hook), (T_REVEAL, T_TOP, s_reveal), (T_TOP, T_HEART, s_top), (T_HEART, T_BASE, s_heart),
    (T_BASE, T_USE, s_base), (T_USE, T_LONG, s_use), (T_LONG, T_CTA, s_long), (T_CTA, DUR + 1, s_cta),
]
XF = 0.28


def events():
    """Beat times for the sound design."""
    pops = [at(w, n) - 0.08 for w, n in (("halia", 1), ("bergamot", 1), ("tangerine", 1), ("teh", 1),
                                          ("neroli", 1), ("kayu", 1), ("musk", 1), ("kayu", 2), ("amber", 1),
                                          ("pejabat", 1), ("kelas", 1), ("dating", 1), ("cuaca", 1), ("wangi", 1),
                                          ("minyak", 1))]
    ticks = [at(w) - 0.08 + 0.12 for w in ("bersih", "kemas", "pening")]
    return {
        "whoosh": [s - 0.2 for s, _, _ in SCENES[1:]],
        "impact": [(B_X, 0.8), (B_HAWAS, 1.0), (B_LONG10 + 0.35, 0.9)],
        "pop": pops + [at("macam"), B_COINS + 0.1, B_DM - 0.05, at("sekarang")],
        "coins": B_COINS,
        "ding": [t + 0.02 for t in ticks],
        "shimmer": [B_HAWAS + 0.1, T_CTA + 0.1],
        "riser": (at("tahan") - 0.05, B_LONG10 + 0.35),
        "taps": [B_DM + 0.35, at("sekarang") + 0.45],
        "tick_from": at("tahan") - 0.05,
        "drop": T_REVEAL,
        "dur": DUR,
    }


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
        lay = layer(c, a)
        fn(c, t)
        if lay:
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
    tmp = os.path.join(out_dir, "_hk_parts")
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
                    os.path.join(out_dir, "_hk_video.mp4")], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", os.path.join(out_dir, "_hk_video.mp4"))


if __name__ == "__main__":
    main()
