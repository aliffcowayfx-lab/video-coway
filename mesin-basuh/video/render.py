#!/usr/bin/env python3
"""Render "Hadiah untuk Mak" — animated story video for the Coway washer & dryer
(1080x1920, 30 fps), frame by frame, synced to the voiceover's word timings.

    python3 video/render.py                      # full render -> output/_video_only.mp4
    python3 video/render.py --still 42.5 a.png   # one frame, for checking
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
PROJ = os.path.dirname(HERE)
FONTS = os.path.join(os.path.dirname(PROJ), "video", "fonts")
W, H, FPS = 1080, 1920, 30
DUR = 96.0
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
GOLD, INK, SKIN, PINK = "#FFB547", "#1A1220", "#F2C49B", "#FF6B8B"
ROSE, ROSE_D, ROSE_L = "#E57B95", "#B9506C", "#FBD9E1"      # Mak's tudung
DRESS, DRESS_D = "#8E5BB5", "#6E4192"                          # Mak's baju kurung
SHIRT, SHIRT_D = "#3FA7D6", "#2C7FA6"                          # anak
KIDSHIRT = "#FFB547"
SKIN_D = "#E2A97F"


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


# ------------------------------------------------------------------ assets
FONT_FILES = {"anton": "Anton-Regular.ttf", "black": "Poppins-Black.ttf",
              "xb": "Poppins-ExtraBold.ttf", "bold": "Poppins-Bold.ttf"}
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


SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


def load_img(name):
    a = np.asarray(Image.open(os.path.join(HERE, name)).convert("RGBA")).copy()
    return skia.Image.fromarray(a, colorType=skia.kRGBA_8888_ColorType)


FRONT = load_img("washer_front.png")   # door centre ~ (0.5, 0.478) of the image, glass radius ~0.30 of width
SIDE = load_img("washer_side.png")

_rng = np.random.default_rng(11)
GRAIN = []
for _ in range(6):
    n = _rng.integers(0, 256, (H // 2, W // 2), dtype=np.uint8)
    g = np.stack([n, n, n, np.full_like(n, 255)], -1)
    GRAIN.append(skia.Image.fromarray(g, colorType=skia.kRGBA_8888_ColorType))


def load_env():
    """Voice loudness per video frame, 0..1."""
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", os.path.join(PROJ, "assets", "voiceover.mp3"),
         "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop = 16000 // FPS
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(a) else 0
                    for i in range(NFRAMES)])
    rms = rms / (np.percentile(rms[rms > 0], 95) + 1e-9)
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


def heart(c, x, y, s, colr=PINK, a=1.0, glow=False):
    if a <= 0.004 or s <= 0.5:
        return
    if glow:
        soft_circle(c, x, y, s * 2.2, colr, 0.45 * a)
    c.drawPath(heart_path(x, y, s), P(colr, a))
    c.drawCircle(x - s * 0.42, y - s * 0.42, s * 0.16, P(WHITE, 0.55 * a))


def check_path(x, y, s):
    return skia.Path().moveTo(x - 0.5 * s, y).lineTo(x - 0.12 * s, y + 0.38 * s).lineTo(x + 0.55 * s, y - 0.4 * s)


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
    pt = skia.Paint(AntiAlias=True)
    pt.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r, [col(colr, a), col(colr, 0)]))
    c.drawPath(p, pt)


def sparkle_ring(c, x, y, rad, n, t, t0, colr=YELLOW, size=22):
    """A burst of sparkles flying out from (x, y), starting at t0."""
    if t < t0:
        return
    k = prog(t, t0, 1.1)
    for i in range(n):
        ang = i * 2 * math.pi / n + 0.4
        d = rad * (0.3 + 0.7 * eo(k)) * (0.75 + 0.25 * ((i * 37) % 5) / 4)
        sparkle(c, x + math.cos(ang) * d, y + math.sin(ang) * d, size * (1 - k * 0.6), colr, 1 - k, rot=t * 90)


def float_hearts(c, x, y, spread, t, t0, n=7, colr=PINK, size=34, rise=420):
    if t < t0:
        return
    for i in range(n):
        st = t0 + i * 0.22
        if t < st:
            continue
        k = ((t - st) / 2.2) % 1.0
        hx_ = x + ((i * 53) % 11 - 5) / 5 * spread + math.sin((t - st) * 3 + i) * 22
        hy = y - k * rise
        a = math.sin(math.pi * k)
        heart(c, hx_, hy, size * (0.7 + 0.3 * ((i * 7) % 3) / 2), colr, 0.9 * a)


# ------------------------------------------------------------------ characters
def eye(c, x, y, r, closed=0.0, tired=0.0, look=(0, 0)):
    """r = head radius."""
    if closed > 0.5:  # happy closed eye  ∩
        arc = skia.Path().addArc(skia.Rect.MakeXYWH(x - r * 0.13, y - r * 0.07, r * 0.26, r * 0.2), 200, 140)
        c.drawPath(arc, P("#2A1A12", stroke=r * 0.05))
        return
    ry = r * 0.105 * (1 - closed * 1.6)
    rx = r * 0.08
    c.drawOval(skia.Rect.MakeXYWH(x - rx + look[0] * r * 0.03, y - ry + look[1] * r * 0.03, rx * 2, ry * 2),
               P("#2A1A12"))
    c.drawCircle(x + r * 0.03 + look[0] * r * 0.03, y - r * 0.035, r * 0.026, P(WHITE))
    if tired > 0:  # heavy upper lid
        c.save()
        c.clipRect(skia.Rect.MakeXYWH(x - r * 0.14, y - r * 0.16, r * 0.28, r * 0.16 * (0.2 + 0.75 * tired)))
        c.drawOval(skia.Rect.MakeXYWH(x - r * 0.13, y - r * 0.15, r * 0.26, r * 0.3), P(SKIN))
        c.restore()
        c.drawLine(x - r * 0.11, y - r * 0.15 + r * 0.16 * (0.2 + 0.75 * tired) - r * 0.012,
                   x + r * 0.11, y - r * 0.15 + r * 0.16 * (0.2 + 0.75 * tired) - r * 0.012,
                   P("#2A1A12", tired, stroke=r * 0.03))
        arc = skia.Path().addArc(skia.Rect.MakeXYWH(x - r * 0.11, y + r * 0.02, r * 0.22, r * 0.14), 20, 140)
        c.drawPath(arc, P(SKIN_D, 0.9 * tired, stroke=r * 0.025))


def mouth(c, cx, my, r, smile, open_=0.0, sad=0.0):
    mw = r * (0.2 + 0.12 * smile)
    if open_ > 0.05 and smile > 0.3:
        mp = skia.Path().moveTo(cx - mw, my - smile * r * 0.04)
        mp.quadTo(cx, my + r * (0.12 + 0.28 * open_), cx + mw, my - smile * r * 0.04)
        mp.close()
        c.drawPath(mp, P("#7A2E2E"))
        c.save()
        c.clipPath(mp, doAntiAlias=True)
        c.drawCircle(cx, my + r * (0.12 + 0.28 * open_), r * 0.13, P("#FF8A8A"))
        c.restore()
        return
    m = skia.Path().moveTo(cx - mw, my - smile * r * 0.05)
    if sad > 0:
        m.quadTo(cx, my - sad * r * 0.12, cx + mw, my)
    else:
        m.quadTo(cx, my + smile * r * 0.26, cx + mw, my - smile * r * 0.05)
    c.drawPath(m, P("#7A3B2E", stroke=r * 0.05))


def head_mak(c, cx, cy, r, smile=0.6, closed=0.0, tired=0.0, t=0.0, open_=0.0, sweat=0.0, tears=0.0,
             look=(0, 0)):
    """Mak, with tudung. r = head radius."""
    c.drawCircle(cx, cy + r * 0.1, r * 1.3, P("#000000", 0.3, blur=r * 0.12))
    # tudung: hood + drape
    hood = skia.Path()
    hood.addCircle(cx, cy - r * 0.06, r * 1.2)
    drape = skia.Path()
    drape.moveTo(cx - r * 1.18, cy - r * 0.1)
    drape.cubicTo(cx - r * 1.35, cy + r * 0.9, cx - r * 1.7, cy + r * 1.5, cx - r * 1.62, cy + r * 1.95)
    drape.quadTo(cx, cy + r * 2.25, cx + r * 1.62, cy + r * 1.95)
    drape.cubicTo(cx + r * 1.7, cy + r * 1.5, cx + r * 1.35, cy + r * 0.9, cx + r * 1.18, cy - r * 0.1)
    drape.close()
    c.drawPath(drape, P(ROSE))
    c.drawPath(hood, P(ROSE))
    # soft fold lines on the drape
    for k in (-1, 1):
        fl = skia.Path().moveTo(cx + k * r * 0.95, cy + r * 0.8)
        fl.quadTo(cx + k * r * 1.15, cy + r * 1.4, cx + k * r * 1.1, cy + r * 1.9)
        c.drawPath(fl, P(ROSE_D, 0.55, stroke=r * 0.05))
    # inner cap band + face
    fo = skia.Rect.MakeXYWH(cx - r * 0.82, cy - r * 0.86, r * 1.64, r * 1.86)
    c.drawOval(fo.makeOutset(r * 0.07, r * 0.07), P(ROSE_L))
    c.drawOval(skia.Rect.MakeXYWH(cx - r * 0.8, cy - r * 0.62, r * 1.6, r * 1.62), P(SKIN))
    c.drawOval(fo.makeOutset(r * 0.07, r * 0.07), P(ROSE_D, 0.5, stroke=r * 0.03))
    pin = (cx + r * 0.72, cy + r * 0.75)
    c.drawCircle(*pin, r * 0.07, P(GOLD))
    # face
    ey = cy + r * 0.12
    brow = P("#3A2A22", stroke=r * 0.055)
    for sg in (-1, 1):
        ex = cx + sg * r * 0.33
        lift = tired * r * 0.07  # worried brows: inner end up
        c.drawLine(ex - sg * r * 0.13, ey - r * 0.25 - lift, ex + sg * r * 0.13, ey - r * 0.25 + lift * 0.3, brow)
        eye(c, ex, ey, r, closed, tired, look)
    if smile > 0:
        for sg in (-1, 1):
            c.drawOval(skia.Rect.MakeXYWH(cx + sg * r * 0.5 - r * 0.15, cy + r * 0.38, r * 0.3, r * 0.15),
                       P(PINK, 0.5 * smile, blur=r * 0.05))
    c.drawCircle(cx, cy + r * 0.34, r * 0.055, P(SKIN_D))
    mouth(c, cx, cy + r * 0.6, r, smile, open_)
    if sweat > 0:
        for k, (sx, sy, ph) in enumerate(((0.95, -0.35, 0.0), (-0.9, -0.15, 0.45))):
            f = ((t * 0.9 + ph) % 1.0)
            dx_, dy_ = cx + sx * r, cy + sy * r + f * r * 0.5
            a = sweat * (1 - f)
            dp = skia.Path()
            rr = r * 0.08
            dp.moveTo(dx_, dy_ - rr * 2.4)
            dp.quadTo(dx_ + rr * 1.2, dy_ - rr * 0.2, dx_, dy_ + rr)
            dp.quadTo(dx_ - rr * 1.2, dy_ - rr * 0.2, dx_, dy_ - rr * 2.4)
            c.drawPath(dp, P("#8FD3FF", a))
            c.drawPath(dp, P(WHITE, a * 0.8, stroke=r * 0.015))
    if tears > 0:  # happy tears
        for sg in (-1, 1):
            f = (t * 0.7 + (0.4 if sg > 0 else 0)) % 1.0
            tx, ty = cx + sg * r * 0.45, ey + r * 0.15 + f * r * 0.45
            c.drawCircle(tx, ty, r * 0.045 * (1 - f * 0.4), P("#9EDCFF", tears * (1 - f)))


def head_anak(c, cx, cy, r, smile=0.6, closed=0.0, kid=False, open_=0.0, look=(0, 0), hair="#1C1C1C"):
    c.drawCircle(cx, cy + r * 0.08, r * 1.05, P("#000000", 0.3, blur=r * 0.12))
    for sg in (-1, 1):
        c.drawCircle(cx + sg * r * 0.95, cy + r * 0.08, r * 0.17, P(SKIN_D))
    c.drawCircle(cx, cy, r, P(SKIN))
    hp = skia.Path()
    hp.moveTo(cx - r * 1.0, cy - r * 0.05)
    hp.cubicTo(cx - r * 1.08, cy - r * 1.3, cx + r * 1.08, cy - r * 1.3, cx + r * 1.0, cy - r * 0.05)
    hp.cubicTo(cx + r * 0.85, cy - r * 0.55, cx + r * 0.2, cy - r * 0.6, cx - r * 0.25, cy - r * 0.48)
    hp.cubicTo(cx - r * 0.7, cy - r * 0.44, cx - r * 0.9, cy - r * 0.3, cx - r * 1.0, cy - r * 0.05)
    c.drawPath(hp, P(hair))
    ey = cy + r * 0.05
    es = 1.25 if kid else 1.0
    for sg in (-1, 1):
        ex = cx + sg * r * 0.36
        c.drawLine(ex - r * 0.14, ey - r * 0.27, ex + r * 0.14, ey - r * 0.29, P(hair, stroke=r * 0.06))
        eye(c, ex, ey, r * es, closed, 0, look)
    if smile > 0:
        for sg in (-1, 1):
            c.drawOval(skia.Rect.MakeXYWH(cx + sg * r * 0.55 - r * 0.14, cy + r * 0.25, r * 0.28, r * 0.14),
                       P(PINK, 0.45 * smile, blur=r * 0.04))
    c.drawCircle(cx, cy + r * 0.2, r * 0.055, P(SKIN_D))
    mouth(c, cx, cy + r * 0.48, r, smile, open_)


def mak_bust(c, cx, cy, r, **kw):
    """Close-up of Mak: shoulders in baju kurung under the tudung."""
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, cy + r * 2.4), skia.Point(0, cy + r * 3.6)],
                                               [col(DRESS), col(DRESS, 0)]))
    body = skia.Path().moveTo(cx - r * 2.0, cy + r * 4.0).lineTo(cx - r * 2.0, cy + r * 2.4)
    body.quadTo(cx - r * 1.95, cy + r * 1.45, cx - r * 1.1, cy + r * 1.4).lineTo(cx + r * 1.1, cy + r * 1.4)
    body.quadTo(cx + r * 1.95, cy + r * 1.45, cx + r * 2.0, cy + r * 2.4).lineTo(cx + r * 2.0, cy + r * 4.0).close()
    c.drawPath(body, p)
    head_mak(c, cx, cy, r, **kw)


def figure(c, x, y, s, who, smile=0.6, closed=0.0, tired=0.0, pose="down", t=0.0, alpha=1.0,
           sil=0.0, sil_col="#120A18", flip=False, open_=0.0, sweat=0.0, look=(0, 0), bob=0.0):
    """Full-body flat figure. (x, y) = ground point; ~400*s tall (kid ~290*s)."""
    if alpha <= 0.004 or s <= 0.01:
        return
    c.save()
    c.translate(x, y - bob)
    c.scale(-s if flip else s, s)
    lp = skia.Paint()
    lp.setAlphaf(alpha)
    c.saveLayer(None, lp)
    kid = who == "kecil"
    if who == "mak":
        hy, hr = -340, 50
        # arms (behind drape)
        armc = DRESS_D
        for sg in (-1, 1):
            if pose == "hug" and sg == 1:
                c.drawLine(40, -255, 128, -258, P(armc, stroke=26))
                c.drawCircle(132, -258, 15, P(SKIN))
            elif pose == "hold" or (pose == "basket"):
                c.drawLine(sg * 44, -250, sg * 34, -175, P(armc, stroke=26))
                c.drawCircle(sg * 30, -170, 15, P(SKIN))
            else:
                c.drawLine(sg * 46, -250, sg * 62, -140, P(armc, stroke=26))
                c.drawCircle(sg * 64, -134, 15, P(SKIN))
        dress = skia.Path()
        dress.moveTo(-50, -280)
        dress.lineTo(50, -280)
        dress.quadTo(70, -150, 84, -14)
        dress.quadTo(0, -2, -84, -14)
        dress.quadTo(-70, -150, -50, -280)
        dress.close()
        c.drawPath(dress, P(DRESS))
        c.drawPath(skia.Path().moveTo(-70, -120).quadTo(0, -108, 70, -120), P(DRESS_D, 0.7, stroke=6))
        for sg in (-1, 1):
            c.drawOval(skia.Rect.MakeXYWH(sg * 30 - 22, -16, 44, 16), P("#3A2A30"))
        head_mak(c, 0, hy, hr, smile, closed, tired, t, open_, sweat, look=look)
    else:
        if kid:
            hy, hr, sh, top, leg = -225, 52, 0.7, -175, 90
            shirt, shirt_d = KIDSHIRT, "#D98F2A"
        else:
            hy, hr, sh, top, leg = -345, 46, 1.0, -292, 150
            shirt, shirt_d = SHIRT, SHIRT_D
        legp = P("#2B3440", stroke=30 * sh + 2)
        for sg in (-1, 1):
            c.drawLine(sg * 16 * sh, -leg, sg * 18 * sh, -12, legp)
            c.drawOval(skia.Rect.MakeXYWH(sg * 18 * sh - 20, -20, 40, 16), P("#1E1E1E"))
        armp = P(shirt_d, stroke=24 * sh + 2)
        ay = top + 22 * sh
        for sg in (-1, 1):
            if pose == "hug" and sg == 1:
                c.drawLine(40 * sh, ay, 125, ay - 2, armp)
                c.drawCircle(128, ay - 2, 14, P(SKIN))
            elif pose == "hold":
                c.drawLine(sg * 44 * sh, ay, sg * 26 * sh, ay + 80 * sh, armp)
                c.drawCircle(sg * 24 * sh, ay + 84 * sh, 14 * sh + 2, P(SKIN))
            elif pose == "think" and sg == 1:
                c.drawLine(44 * sh, ay, 40 * sh, ay + 70 * sh, armp)
                c.drawLine(40 * sh, ay + 70 * sh, 22 * sh, hy + hr * 1.05, armp)
                c.drawCircle(18 * sh, hy + hr * 1.08, 15, P(SKIN))
            elif pose == "wave" and sg == 1:
                wv = math.sin(t * 9) * 12
                c.drawLine(44 * sh, ay, 92 * sh + wv * 0.3, ay - 90 * sh, armp)
                c.drawCircle(94 * sh + wv * 0.3, ay - 96 * sh, 15 * sh + 2, P(SKIN))
            else:
                c.drawLine(sg * 46 * sh, ay, sg * 58 * sh, ay + 110 * sh, armp)
                c.drawCircle(sg * 60 * sh, ay + 116 * sh, 14 * sh + 2, P(SKIN))
        rrect(c, -50 * sh, top, 100 * sh, (-leg + 14) - top, 40 * sh, P(shirt))
        if not kid:
            c.drawPath(skia.Path().moveTo(-16, top + 2).lineTo(0, top + 26).lineTo(16, top + 2), P(WHITE, 0.9, stroke=7))
        head_anak(c, 0, hy, hr, smile, closed, kid, open_, look)
    if sil > 0.004:  # silhouette overlay (same shape, one colour)
        sp = skia.Paint(Color=col(sil_col, sil))
        sp.setBlendMode(skia.BlendMode.kSrcATop)
        c.drawRect(skia.Rect.MakeXYWH(-300, -700, 600, 720), sp)
    c.restore()
    c.restore()


# ------------------------------------------------------------------ product
def washer(c, x, y, h, img="side", alpha=1.0, glow=None, glow_a=0.6, rot=0.0, spin=0.0, t=0.0, shadow=True):
    """Draw the product photo centred at (x, y), height h. spin>0 animates water in the front door."""
    if alpha <= 0.004 or h <= 1:
        return
    im = SIDE if img == "side" else FRONT
    s = h / im.height()
    w = im.width() * s
    if glow:
        soft_circle(c, x, y, h * 0.78, glow, glow_a * alpha)
    if shadow:
        c.drawOval(skia.Rect.MakeXYWH(x - w * 0.5, y + h * 0.45, w * 1.0, h * 0.09), P("#000000", 0.5 * alpha, blur=20))
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(alpha)
    c.drawImageRect(im, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), SAMP, p)
    if spin > 0 and img == "front":
        dcx, dcy, dr = 0, -h / 2 + h * 0.478, w * 0.29
        c.save()
        c.clipPath(skia.Path().addCircle(dcx, dcy, dr), doAntiAlias=True)
        lvl = dcy + dr * 0.15
        wave = skia.Path().moveTo(dcx - dr, lvl)
        for i in range(41):
            xx = dcx - dr + i * dr * 2 / 40
            wave.lineTo(xx, lvl + math.sin(i * 0.5 + t * 7) * dr * 0.06)
        wave.lineTo(dcx + dr, dcy + dr).lineTo(dcx - dr, dcy + dr).close()
        c.drawPath(wave, P("#5EC8F2", 0.45 * spin * alpha))
        for i in range(9):
            ang = t * 4.5 + i * 2 * math.pi / 9
            rr = dr * (0.35 + 0.45 * ((i * 3) % 4) / 3)
            c.drawCircle(dcx + math.cos(ang) * rr, dcy + math.sin(ang) * rr, dr * 0.06,
                         P(WHITE, 0.55 * spin * alpha, stroke=dr * 0.018))
        c.restore()
    c.restore()


# ------------------------------------------------------------------ icons
def thought_cloud(c, x, y, w, h, a, fill=WHITE, tail=None):
    if a <= 0.004:
        return
    pth = skia.Path()
    n = 11
    for i in range(n):
        ang = i * 2 * math.pi / n
        pth.addCircle(x + math.cos(ang) * w * 0.42, y + math.sin(ang) * h * 0.38, min(w, h) * 0.2)
    pth.addOval(skia.Rect.MakeXYWH(x - w * 0.45, y - h * 0.42, w * 0.9, h * 0.84))
    c.drawPath(pth, P("#000000", 0.3 * a, blur=16))
    c.drawPath(pth, P(fill, a))
    if tail:
        tx, ty = tail
        for k, rr in enumerate((26, 17, 10)):
            f = 0.25 + k * 0.28
            c.drawCircle(lerp(x, tx, 0.55 + k * 0.17), lerp(y + h * 0.4, ty, f + 0.1), rr, P(fill, a))


def shirt_icon(c, x, y, s, colr=SHIRT, a=1.0):
    p = skia.Path()
    p.moveTo(x - 0.25 * s, y - 0.42 * s)
    p.lineTo(x - 0.55 * s, y - 0.22 * s)
    p.lineTo(x - 0.42 * s, y + 0.02 * s)
    p.lineTo(x - 0.3 * s, y - 0.05 * s)
    p.lineTo(x - 0.3 * s, y + 0.45 * s)
    p.lineTo(x + 0.3 * s, y + 0.45 * s)
    p.lineTo(x + 0.3 * s, y - 0.05 * s)
    p.lineTo(x + 0.42 * s, y + 0.02 * s)
    p.lineTo(x + 0.55 * s, y - 0.22 * s)
    p.lineTo(x + 0.25 * s, y - 0.42 * s)
    p.quadTo(x, y - 0.25 * s, x - 0.25 * s, y - 0.42 * s)
    p.close()
    c.drawPath(p, P(colr, a))
    c.drawPath(p, P(INK, a * 0.5, stroke=s * 0.03))


def bubbles(c, x, y, s, t, a=1.0):
    for i in range(7):
        ph = (t * 0.6 + i / 7) % 1.0
        bx = x + math.sin(i * 2.3 + t * 2) * s * 0.4
        by = y - ph * s * 0.9
        r = s * (0.06 + 0.05 * ((i * 5) % 3))
        c.drawCircle(bx, by, r, P(WHITE, a * (1 - ph) * 0.9, stroke=s * 0.02))
        c.drawCircle(bx - r * 0.35, by - r * 0.35, r * 0.2, P(WHITE, a * (1 - ph) * 0.9))


def broom_icon(c, x, y, s, a=1.0, rot=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.drawLine(0, -0.55 * s, 0, 0.1 * s, P("#B5793D", a, stroke=s * 0.07))
    b = skia.Path().moveTo(-0.12 * s, 0.1 * s).lineTo(0.12 * s, 0.1 * s).lineTo(0.28 * s, 0.5 * s)
    b.lineTo(-0.28 * s, 0.5 * s).close()
    c.drawPath(b, P(YELLOW, a))
    for k in range(-3, 4):
        c.drawLine(k * 0.06 * s, 0.2 * s, k * 0.085 * s, 0.48 * s, P(GOLD, a, stroke=s * 0.02))
    rrect(c, -0.15 * s, 0.06 * s, 0.3 * s, 0.08 * s, 0.03 * s, P(RED, a))
    c.restore()


def pot_icon(c, x, y, s, t, a=1.0):
    rrect(c, x - 0.45 * s, y - 0.12 * s, 0.9 * s, 0.5 * s, 0.14 * s, P("#E25B45", a))
    rrect(c, x - 0.52 * s, y - 0.2 * s, 1.04 * s, 0.12 * s, 0.06 * s, P("#B8412F", a))
    for sg in (-1, 1):
        rrect(c, x + sg * 0.5 * s - 0.08 * s, y - 0.02 * s, 0.16 * s, 0.08 * s, 0.04 * s, P("#B8412F", a))
    c.drawCircle(x, y - 0.27 * s, 0.06 * s, P("#B8412F", a))
    for k in (-1, 0, 1):
        st = skia.Path()
        x0 = x + k * 0.2 * s
        for i in range(13):
            yy = y - 0.38 * s - i * 0.035 * s
            xx = x0 + math.sin(i * 0.7 + t * 5 + k) * 0.06 * s
            st.moveTo(xx, yy) if i == 0 else st.lineTo(xx, yy)
        c.drawPath(st, P(WHITE, 0.6 * a, stroke=s * 0.035))


def house_icon(c, x, y, s, a=1.0):
    roof = skia.Path().moveTo(x - 0.5 * s, y - 0.05 * s).lineTo(x, y - 0.48 * s).lineTo(x + 0.5 * s, y - 0.05 * s).close()
    rrect(c, x - 0.38 * s, y - 0.1 * s, 0.76 * s, 0.55 * s, 0.04 * s, P("#FFE7C2", a))
    c.drawPath(roof, P(RED, a))
    rrect(c, x - 0.1 * s, y + 0.12 * s, 0.2 * s, 0.33 * s, 0.03 * s, P("#B5793D", a))


def bulb_icon(c, x, y, s, a=1.0, glow=1.0):
    if a <= 0.004:
        return
    soft_circle(c, x, y, s * 1.4, YELLOW, 0.6 * a * glow)
    rays(c, x, y, 12, s * 1.3, 0, YELLOW, 0.5 * a * glow, 0.25)
    c.drawCircle(x, y, s * 0.5, P(YELLOW, a))
    c.drawCircle(x - s * 0.18, y - s * 0.18, s * 0.12, P(WHITE, 0.8 * a))
    rrect(c, x - s * 0.22, y + s * 0.42, s * 0.44, s * 0.3, s * 0.06, P("#9AA5B1", a))
    for k in range(2):
        c.drawLine(x - s * 0.22, y + s * (0.52 + k * 0.1), x + s * 0.22, y + s * (0.52 + k * 0.1), P("#6B7682", a, stroke=s * 0.03))


def gift_box(c, x, y, s, lid=0.0, lid_rot=0.0, a=1.0, shake=0.0, body="#E8455B", ribbon=YELLOW, glow=0.0):
    """(x, y) = bottom centre; s = box width. lid = how far the lid has lifted (px multiple of s)."""
    if a <= 0.004 or s <= 1:
        return
    c.save()
    c.translate(x, y)
    c.rotate(shake)
    bw, bh = s, s * 0.72
    if glow > 0:
        soft_circle(c, 0, -bh, s * 1.1, "#FFE9A8", glow)
        rays(c, 0, -bh, 16, s * 1.6, 0, "#FFE9A8", glow * 0.7, 0.35)
    c.drawOval(skia.Rect.MakeXYWH(-bw * 0.55, -bh * 0.06, bw * 1.1, bh * 0.14), P("#000000", 0.4 * a, blur=16))
    rrect(c, -bw / 2, -bh, bw, bh, s * 0.04, P(body, a))
    rrect(c, -bw / 2, -bh, bw * 0.18, bh, s * 0.02, P("#000000", 0.12 * a))
    rrect(c, -s * 0.08, -bh, s * 0.16, bh, 0, P(ribbon, a))
    # lid
    c.save()
    c.translate(0, -bh - lid * s)
    c.rotate(lid_rot)
    lw, lh = s * 1.1, s * 0.2
    rrect(c, -lw / 2, -lh, lw, lh, s * 0.04, P(body, a))
    rrect(c, -lw / 2, -lh * 0.25, lw, lh * 0.25, 0, P("#000000", 0.15 * a))
    rrect(c, -s * 0.08, -lh, s * 0.16, lh, 0, P(ribbon, a))
    for sg in (-1, 1):  # bow
        bow = skia.Path().moveTo(0, -lh)
        bow.cubicTo(sg * s * 0.18, -lh - s * 0.32, sg * s * 0.44, -lh - s * 0.18, sg * s * 0.05, -lh - s * 0.02)
        bow.close()
        c.drawPath(bow, P(ribbon, a))
        c.drawPath(bow, P("#D9A21E", a, stroke=s * 0.015))
    c.drawCircle(0, -lh - s * 0.03, s * 0.06, P("#F2B21A", a))
    c.restore()
    c.restore()


def price_tag(c, x, y, s, a=1.0, rot=0.0, label="RM"):
    if a <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    p = skia.Path()
    p.moveTo(-0.6 * s, -0.3 * s)
    p.lineTo(0.35 * s, -0.3 * s)
    p.lineTo(0.62 * s, 0)
    p.lineTo(0.35 * s, 0.3 * s)
    p.lineTo(-0.6 * s, 0.3 * s)
    p.close()
    c.drawPath(p, P("#000000", 0.35 * a, blur=12))
    c.drawPath(p, P("#FFE08A", a))
    c.drawPath(p, P("#C9971F", a, stroke=s * 0.03))
    c.drawCircle(0.38 * s, 0, 0.06 * s, P("#C9971F", a))
    text(c, label, -0.12 * s, 0, s * 0.34, "#7A5200", "black", alpha=a)
    c.restore()


def big_x(c, x, y, s, f, colr=RED):
    if f <= 0:
        return
    for k, (dx0, dy0) in enumerate(((-1, -1), (1, -1))):
        ff = clamp(f * 2 - k)
        if ff <= 0:
            continue
        pth = skia.Path().moveTo(x + dx0 * s, y + dy0 * s).lineTo(x - dx0 * s, y - dy0 * s)
        c.drawPath(partial(pth, eo(ff)), P(colr, 1, stroke=s * 0.22))


def shield_icon(c, x, y, s, a=1.0):
    p = skia.Path()
    p.moveTo(x, y - 0.5 * s)
    p.quadTo(x + 0.3 * s, y - 0.36 * s, x + 0.45 * s, y - 0.38 * s)
    p.quadTo(x + 0.48 * s, y + 0.25 * s, x, y + 0.52 * s)
    p.quadTo(x - 0.48 * s, y + 0.25 * s, x - 0.45 * s, y - 0.38 * s)
    p.quadTo(x - 0.3 * s, y - 0.36 * s, x, y - 0.5 * s)
    p.close()
    c.drawPath(p, P(TEAL, a))
    c.drawPath(check_path(x, y, s * 0.55), P(WHITE, a, stroke=s * 0.1))


def wrench_icon(c, x, y, s, a=1.0):
    c.save()
    c.translate(x, y)
    c.rotate(-45)
    rrect(c, -0.08 * s, -0.25 * s, 0.16 * s, 0.7 * s, 0.08 * s, P(YELLOW, a))
    c.drawCircle(0, -0.3 * s, 0.2 * s, P(YELLOW, a))
    rrect(c, -0.07 * s, -0.55 * s, 0.14 * s, 0.25 * s, 0.03 * s, P("#1B3A4B", a))
    c.restore()


def headset_icon(c, x, y, s, a=1.0):
    arc = skia.Path().addArc(skia.Rect.MakeXYWH(x - 0.4 * s, y - 0.45 * s, 0.8 * s, 0.8 * s), 180, 180)
    c.drawPath(arc, P(PINK, a, stroke=s * 0.09))
    for sg in (-1, 1):
        rrect(c, x + sg * 0.4 * s - 0.11 * s, y - 0.1 * s, 0.22 * s, 0.34 * s, 0.08 * s, P(PINK, a))
    mic = skia.Path().moveTo(x + 0.38 * s, y + 0.2 * s).quadTo(x + 0.3 * s, y + 0.45 * s, x + 0.02 * s, y + 0.42 * s)
    c.drawPath(mic, P(PINK, a, stroke=s * 0.06))
    c.drawCircle(x, y + 0.42 * s, 0.06 * s, P(PINK, a))


def wind_icon(c, x, y, s, t, a=1.0):
    for k in range(3):
        yy = y + (k - 1) * 0.25 * s
        ln = 0.8 - 0.15 * abs(k - 1)
        p = skia.Path().moveTo(x - 0.45 * s, yy)
        for i in range(21):
            xx = x - 0.45 * s + i * ln * s / 20
            p.lineTo(xx, yy + math.sin(i * 0.6 - t * 8 + k) * 0.05 * s)
        c.drawPath(p, P("#FFB38A", a, stroke=s * 0.07))


def family_icon(c, x, y, s, a=1.0):
    """Four people, tallest to smallest; (x, y) = centre of their feet line."""
    for dx, sc, colr in ((-0.5, 1.0, SHIRT), (-0.17, 0.92, ROSE), (0.14, 0.68, KIDSHIRT), (0.4, 0.56, TEAL)):
        px, hh = x + dx * s, s * 0.62 * sc
        c.drawCircle(px, y - hh * 0.8, hh * 0.17, P(colr, a))
        c.save()
        c.clipRect(skia.Rect.MakeXYWH(px - hh, y - hh * 0.6, hh * 2, hh * 0.6))
        rrect(c, px - hh * 0.24, y - hh * 0.58, hh * 0.48, hh * 0.9, hh * 0.22, P(colr, a))
        c.restore()


def pill(c, x, y, w, h, bg, a=1.0, sc=1.0, border=None):
    if a <= 0.004 or sc <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    rrect(c, -w / 2, -h / 2 + 8, w, h, h / 2, P("#000000", 0.4 * a, blur=14))
    rrect(c, -w / 2, -h / 2, w, h, h / 2, P(bg, a))
    if border:
        rrect(c, -w / 2, -h / 2, w, h, h / 2, P(border, a, stroke=5))
    c.restore()


def card(c, x, y, w, h, a=1.0, sc=1.0, bg="#FFFFFF", bg_a=0.1, border=WHITE, border_a=0.35, r=40):
    if a <= 0.004 or sc <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    rrect(c, -w / 2, -h / 2 + 12, w, h, r, P("#000000", 0.35 * a, blur=22))
    rrect(c, -w / 2, -h / 2, w, h, r, P(bg, bg_a * a))
    rrect(c, -w / 2, -h / 2, w, h, r, P(border, border_a * a, stroke=4))
    c.restore()


# ------------------------------------------------------------------ captions
WORDS = json.load(open(os.path.join(HERE, "captions.json")))
CAPTION_OFF = [(0.0, 1.12), (62.1, 75.44), (84.4, 999)]  # graphics carry the words here
CAP_Y = 1430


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
            if chunks[i + 1][0]["s"] - ch[-1]["e"] < 0.8:
                e = min(e, chunks[i + 1][0]["s"] - 0.06)
            e = max(e, ch[-1]["e"])
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)


def clean(w):
    return w.strip(".,?").upper()


def draw_captions(c, t):
    if any(a <= t < b for a, b in CAPTION_OFF):
        return
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        size = 72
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
            colr = YELLOW if active else (WHITE if spoken else "#E7D6E0")
            text(c, clean(w["w"]), x + wd * sc / 2, y, size, colr, "black", stroke=13, shadow=1,
                 alpha=a_in * a_out * (1 if spoken else 0.75), scale=sc)
            x += wd * sc + gap
        c.restore()


# ------------------------------------------------------------------ background
PALETTE = [  # time, top, bottom, glow
    (0.0, "#4A1830", "#12050C", "#FF8FB0"),     # title: warm rose
    (1.15, "#1D1838", "#07060F", "#9C8CFF"),    # question: dusk violet
    (4.6, "#120E24", "#040308", "#7C6CFF"),     # mystery silhouette
    (12.2, "#4A2A10", "#140903", "#FFC870"),    # Mak revealed: golden
    (23.08, "#3A1E2C", "#0F070C", "#FF9DB5"),   # tired / smile
    (27.9, "#14263E", "#050A12", "#7FC4FF"),    # anak thinks
    (35.7, "#3E1420", "#100406", "#FFB547"),    # surprise
    (41.4, "#063F48", "#01151A", "#19D3C5"),    # product: fresh teal
    (47.42, "#3E1F33", "#10060D", "#FF9DB5"),   # Mak smiles
    (57.48, "#06424A", "#011218", "#19D3C5"),   # range + service
    (75.44, "#2A1530", "#09040C", "#FFC0D0"),   # ingat
    (84.4, "#074650", "#02141A", "#5FF0E0"),    # end
]


def palette(t):
    cur = [hx(x) for x in PALETTE[0][1:]]
    for k in PALETTE[1:]:
        if t >= k[0]:
            f = eio(prog(t, k[0], 0.7))
            cur = [mix(cur[i], k[1 + i], f) for i in range(3)]
    return cur


PARTS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(6, 30), _rng.uniform(0.04, 0.18),
          _rng.uniform(10, 40), _rng.uniform(0, 6.28)) for _ in range(34)]


def draw_bg(c, t):
    top, bot, glow = palette(t)
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    e = env(t)
    soft_circle(c, CX, 720, 760 + 120 * e, glow, 0.2 + 0.25 * e)
    for x, y, r, a, sp, ph in PARTS:
        yy = (y - t * sp) % (H + 100) - 50
        xx = x + math.sin(t * 0.5 + ph) * 30
        soft_circle(c, xx, yy, r * (1 + 0.4 * e), glow, a * (0.7 + 0.6 * e))


FLASHES = [12.2, 41.56, 84.66]
IMPACTS = [(12.2, 24), (37.42, 16), (41.56, 30), (49.86, 14), (84.66, 18)]


def draw_overlay(c, t, frame):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.45), H * 0.72,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.6)],
                                               [0, 0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    g = skia.Paint()
    g.setAlphaf(0.06)
    g.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(GRAIN[frame % len(GRAIN)], skia.Rect.MakeWH(W, H), skia.SamplingOptions(), g)
    for tf in FLASHES:
        a = 0.5 * decay(t, tf, 12) if t >= tf else 0
        if a > 0.01:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, a))
    # fade from / to black
    fa = max(1 - prog(t, 0, 0.25), prog(t, DUR - 0.6, 0.6))
    if fa > 0.004:
        c.drawRect(skia.Rect.MakeWH(W, H), P("#000000", fa))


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


def ground(c, y, a=1.0, colr="#000000"):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, y), skia.Point(0, y + 300)],
                                               [col(colr, 0.35 * a), col(colr, 0)]))
    c.drawRect(skia.Rect.MakeXYWH(0, y, W, 300), p)
    c.drawLine(80, y, W - 80, y, P(WHITE, 0.12 * a, stroke=3))


def title(c, s, y, size, colr, t0, t, glow=None, fnt="anton", stroke=14, d=0.4):
    text(c, s, CX, y, size, colr, fnt, stroke=stroke, shadow=1, scale=pop(t, t0, d), glow=glow)


# ------------------------------------------------------------------ scenes
def s_title(c, t):  # 0 - 1.15  "Hadiah untuk Mak"
    e = env(t)
    rays(c, CX, 760, 18, 1300, t * 25, "#FFC0D0", 0.25 * eo(prog(t, 0, 0.3)))
    sc = pop(t, 0.0, 0.5)
    gift_box(c, CX, 1080, 420 * sc, lid=0.03 * math.sin(t * 9), shake=4 * math.sin(t * 14) * decay(t, 0.3, 2),
             glow=0.35 + 0.3 * e)
    float_hearts(c, CX, 640, 260, t, 0.25, n=6)
    title(c, "HADIAH", 260, 190, WHITE, 0.0, t, glow=PINK)
    title(c, "UNTUK MAK", 430, 150, YELLOW, 0.6, t, glow=GOLD)
    heart(c, CX + 360, 420, 46 * pop(t, 0.74), PINK, 1, glow=True)


def s_soalan(c, t):  # 1.15 - 4.6  "Pernah tak kita terfikir / sejak kita kecil"
    e = env(t)
    ca = eo(prog(t, 1.2, 0.4))
    cs = pop(t, 1.2, 0.5)
    c.save()
    c.translate(CX, 640)
    c.scale(cs, cs)
    c.translate(-CX, -640)
    thought_cloud(c, CX, 640, 820, 640, ca, tail=(CX - 160, 1130))
    # big "?" until "Sejak", then the childhood memory
    qa = 1 - prog(t, 3.65, 0.25)
    for k, (qx, qy, qs) in enumerate(((CX, 640, 330), (CX - 250, 560, 120), (CX + 250, 590, 140))):
        bob = math.sin(t * 4 + k) * 12
        text(c, "?", qx, qy + bob, qs * pop(t, 1.74 + k * 0.15, 0.4), "#7C6CFF", "anton", alpha=qa * ca)
    if t >= 3.65:
        k = eo(prog(t, 3.65, 0.4))
        c.save()
        c.clipPath(skia.Path().addOval(skia.Rect.MakeXYWH(CX - 340, 380, 680, 520)), doAntiAlias=True)
        p = skia.Paint()
        p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 380), skia.Point(0, 900)],
                                                   [col("#FFE9C9", k), col("#FFC9A6", k)]))
        c.drawRect(skia.Rect.MakeXYWH(CX - 340, 380, 680, 520), p)
        c.drawRect(skia.Rect.MakeXYWH(CX - 340, 800, 680, 120), P("#E7A97E", k))
        figure(c, CX, 860, 1.25 * pop(t, 4.04, 0.45), "kecil", smile=0.9, pose="wave", t=t)
        sparkle(c, CX - 200, 520, 22, YELLOW, k * (0.6 + 0.4 * math.sin(t * 6)), t * 60)
        sparkle(c, CX + 210, 600, 16, YELLOW, k * (0.6 + 0.4 * math.sin(t * 5 + 1)), t * 60)
        c.restore()
    c.restore()
    # the adult wondering, bottom-left
    figure(c, 280, 1330, 0.95 * eo(prog(t, 1.3, 0.5)), "anak", smile=0.2, pose="think", t=t,
           look=(1, -1), bob=3 * math.sin(t * 2))


def s_siapa(c, t):  # 4.6 - 12.84  "siapa yang paling banyak berkorban... Jawapannya, Mak"
    e = env(t)
    reveal = eo(prog(t, 12.2, 0.45))
    gy = 1180
    # backlight
    rays(c, CX, 640, 22, 1300, t * 8, "#FFE2A0" if reveal > 0 else "#9C8CFF", 0.12 + 0.3 * reveal)
    soft_circle(c, CX, 700, 520 + 80 * e, "#B9A8FF", 0.4 * (1 - reveal))
    soft_circle(c, CX, 700, 600, "#FFD88A", 0.6 * reveal)
    ground(c, gy)
    # heart behind her on "berkorban"
    hb = pop(t, 6.08, 0.45) * (1 + 0.06 * math.sin(t * 8))
    heart(c, CX, 560, 230 * hb, PINK if reveal > 0 else "#FF6B8B", 0.35 + 0.25 * reveal, glow=True)
    # Mak (silhouette until the reveal)
    tired = clamp(prog(t, 8.6, 0.4) - reveal)
    basket_a = eo(prog(t, 8.3, 0.4)) * (1 - prog(t, 11.4, 0.4))
    figure(c, CX, gy, 1.6 * pop(t, 4.62, 0.5), "mak", smile=0.25 + 0.65 * reveal, tired=tired * 0.8,
           pose="basket" if basket_a > 0.5 else "down", t=t, sil=1 - reveal, sweat=tired * (1 - reveal),
           closed=1.0 if t > 12.5 else 0.0, bob=4 * math.sin(t * 2.5))
    if basket_a > 0.01:  # laundry basket she carries
        bx, by = CX, gy - 270
        bs = 1 - reveal
        rrect(c, bx - 120, by - 10, 240, 120, 24, P("#120A18" if bs > 0.5 else "#C98B4A", basket_a))
        for k in range(4):
            c.drawLine(bx - 100 + k * 66, by + 6, bx - 100 + k * 66, by + 96, P("#2A1F33", basket_a * 0.8, stroke=6))
        for k, colr in enumerate((SHIRT, PINK, YELLOW)):
            c.drawCircle(bx - 60 + k * 60, by - 12, 38, P("#1A1124" if bs > 0.5 else colr, basket_a))
    # children who are "tak susah"
    for k, (kx, fl) in enumerate(((CX - 330, False), (CX + 330, True))):
        ka = pop(t, 9.68 + k * 0.18, 0.45)
        figure(c, kx, gy, 0.95 * ka, "kecil", smile=0.9, pose="wave" if k == 0 else "down", t=t, flip=fl,
               closed=1.0 if t > 10.4 else 0.0, bob=abs(math.sin(t * 5 + k)) * 10 * prog(t, 10.4, 0.2))
        if t >= 10.4:
            sparkle_ring(c, kx, gy - 330, 160, 6, t, 10.4 + k * 0.1, YELLOW, 20)
    # "?" over the silhouette until "Jawapannya"
    qa = eo(prog(t, 4.9, 0.3)) * (1 - prog(t, 11.55, 0.3))
    text(c, "?", CX, 230 + math.sin(t * 3) * 10, 220, "#B9A8FF", "anton", alpha=qa, glow="#7C6CFF")
    # the answer
    if t >= 12.2:
        title(c, "MAK", 250, 260, YELLOW, 12.2, t, glow=GOLD, stroke=16)
        sparkle_ring(c, CX, 600, 520, 14, t, 12.2, "#FFE9A8", 30)
        heart(c, CX + 220, 170, 50 * pop(t, 12.45), PINK, 1, glow=True)
        heart(c, CX - 230, 190, 36 * pop(t, 12.55), PINK, 1, glow=True)


def s_besar(c, t):  # 12.84 - 15.98  "Dari kita kecil sampailah kita dewasa"
    gy = 1200
    ground(c, gy)
    figure(c, 330, gy, 1.45, "mak", smile=0.8, t=t, look=(1, 0), bob=3 * math.sin(t * 2.4))
    # growth ruler
    rx = 930
    rrect(c, rx - 22, gy - 760, 44, 760, 12, P(WHITE, 0.14))
    for k in range(9):
        yy = gy - 80 - k * 80
        c.drawLine(rx - 22, yy, rx + (10 if k % 2 else 22), yy, P(WHITE, 0.45, stroke=5))
    g = eio(prog(t, 14.34, 1.4))
    kid_a, man_a = 1 - eo(prog(t, 14.9, 0.4)), eo(prog(t, 14.9, 0.4))
    sx = pop(t, 13.42, 0.45)
    hgt = lerp(290 * 1.25, 400 * 1.5, g)
    figure(c, 680, gy, 1.25 * (1 + 0.15 * g) * sx, "kecil", smile=0.9, t=t, alpha=kid_a, look=(-1, 0),
           pose="wave")
    figure(c, 680, gy, lerp(1.05, 1.5, g) * sx, "anak", smile=0.8, t=t, alpha=man_a, look=(-1, 0))
    # height marker
    my = gy - hgt * sx
    c.drawLine(rx - 70, my, rx + 40, my, P(YELLOW, sx, stroke=8))
    c.drawPath(skia.Path().moveTo(rx - 90, my - 16).lineTo(rx - 66, my).lineTo(rx - 90, my + 16).close(), P(YELLOW, sx))
    for k in range(5):  # rising sparkles while growing
        if 14.34 <= t <= 15.9:
            yy = gy - ((t * 260 + k * 120) % 600)
            sparkle(c, 680 + math.sin(k * 2 + t * 3) * 120, yy, 16, YELLOW, 0.8, t * 80)
    text(c, "KECIL", CX, 250, 140 * pop(t, 13.76), WHITE, "anton", stroke=14, shadow=1, glow=TEAL,
         alpha=1 - prog(t, 15.3, 0.12))
    text(c, "DEWASA", CX, 250, 150 * pop(t, 15.38, 0.4), YELLOW, "anton", stroke=14, shadow=1, glow=GOLD)


def s_kerja(c, t):  # 15.98 - 23.08  "Mak tak pernah berhenti ... basuh baju, kemas rumah, masak"
    e = env(t)
    gy = 900
    # spinning clock behind her: never stops
    ck = pop(t, 16.0, 0.5)
    c.drawCircle(CX, 540, 300 * ck, P(WHITE, 0.08))
    c.drawCircle(CX, 540, 300 * ck, P(WHITE, 0.25, stroke=10))
    for k in range(12):
        ang = k * math.pi / 6
        c.drawLine(CX + math.cos(ang) * 260 * ck, 540 + math.sin(ang) * 260 * ck, CX + math.cos(ang) * 285 * ck,
                   540 + math.sin(ang) * 285 * ck, P(WHITE, 0.4, stroke=8))
    for spd, ln, wdt in ((5.0, 230, 10), (0.8, 160, 14)):
        ang = t * spd - math.pi / 2
        c.drawLine(CX, 540, CX + math.cos(ang) * ln * ck, 540 + math.sin(ang) * ln * ck, P(YELLOW, 0.5, stroke=wdt))
    ground(c, gy, 0.6)
    busy = math.sin(t * 9)
    figure(c, CX, gy, 1.2 * pop(t, 15.98, 0.45), "mak", smile=0.6, pose="hold", t=t, bob=abs(busy) * 10,
           look=(math.sin(t * 2), 0))
    # motion lines
    for sg in (-1, 1):
        for k in range(3):
            yy = gy - 340 + k * 60
            c.drawLine(CX + sg * 130, yy, CX + sg * (170 + 30 * abs(busy)), yy - 10, P(WHITE, 0.35, stroke=6))
    # "macam-macam": little task dots orbiting
    if t >= 17.82:
        oa = eo(prog(t, 17.82, 0.4)) * (1 - prog(t, 19.2, 0.3))
        for k in range(6):
            ang = t * 1.6 + k * math.pi / 3
            ox, oy = CX + math.cos(ang) * 400, 560 + math.sin(ang) * 250
            if k % 3 == 0:
                shirt_icon(c, ox, oy, 70, PINK, oa)
            elif k % 3 == 1:
                broom_icon(c, ox, oy, 70, oa)
            else:
                pot_icon(c, ox, oy, 60, t, oa)
    # three chore cards
    cards = [(19.38, "BASUH BAJU", 0), (21.01, "KEMAS RUMAH", 1), (21.98, "MASAK", 2)]
    for t0, lab, k in cards:
        x = 200 + k * 340
        y = 1110
        sc = pop(t, t0, 0.42)
        act = t0 <= t < (cards[k + 1][0] if k < 2 else 23.1)
        card(c, x, y, 300, 300, 1, sc, bg=YELLOW if act else WHITE, bg_a=0.22 if act else 0.1,
             border=YELLOW if act else WHITE, border_a=0.9 if act else 0.35)
        if sc <= 0.01:
            continue
        c.save()
        c.translate(x, y)
        c.scale(sc, sc)
        if k == 0:
            shirt_icon(c, 0, -30, 140, SHIRT)
            bubbles(c, 0, 0, 200, t)
        elif k == 1:
            house_icon(c, -20, -30, 150)
            broom_icon(c, 70, -20, 130, rot=20 * math.sin(t * 8))
        else:
            pot_icon(c, 0, -10, 150, t)
        text(c, lab, 0, 105, 44, WHITE, "anton", stroke=8)
        c.restore()


def s_penat(c, t):  # 23.08 - 27.9  "Kadang-kadang kita nampak Mak penat. Tapi Mak tetap senyum"
    e = env(t)
    sm = eo(prog(t, 26.24, 0.6))
    tired = eo(prog(t, 23.5, 0.8)) * (1 - sm)
    soft_circle(c, CX, 700, 640, "#FFD88A", 0.5 * sm)
    rays(c, CX, 700, 18, 1200, t * 12, "#FFE2A0", 0.25 * sm)
    zs = pop(t, 23.08, 0.5)
    c.save()
    mak_bust(c, CX, 640, 220 * zs, smile=lerp(0.05, 1.0, sm), closed=1.0 if sm > 0.5 else 0.0,
             tired=tired, t=t, sweat=eo(prog(t, 25.1, 0.4)) * (1 - sm), open_=0.5 * sm)
    c.restore()
    if sm > 0:
        sparkle_ring(c, CX, 640, 470, 12, t, 27.34, YELLOW, 32)
        float_hearts(c, CX - 400, 900, 60, t, 26.6, n=5, size=40)
        float_hearts(c, CX + 400, 900, 60, t, 26.7, n=5, size=40)
    # tiny "zzz/sigh" puffs while tired
    for k in range(3):
        f = ((t * 0.7 + k / 3) % 1.0)
        a = tired * (1 - f) * prog(t, 24.0, 0.3)
        c.drawCircle(CX + 330 + f * 70, 420 - f * 160, 18 + f * 26, P(WHITE, 0.35 * a))
    if t >= 25.1:
        text(c, "PENAT...", CX, 170, 110 * pop(t, 25.1), "#BFC8E0", "anton", stroke=12, shadow=1,
             alpha=1 - sm)
    text(c, "TETAP SENYUM", CX, 170, 130 * pop(t, 26.8), YELLOW, "anton", stroke=14, shadow=1, glow=GOLD)


def s_fikir(c, t):  # 27.9 - 35.7  "Sampailah satu hari, anak Mak terfikir... kami pula bahagiakan Mak?"
    e = env(t)
    # calendar flip for "satu hari"
    ca = pop(t, 28.19, 0.4) * (1 - eo(prog(t, 29.3, 0.4)))
    if ca > 0.01:
        c.save()
        c.translate(CX, 600)
        c.scale(ca, ca)
        rrect(c, -170, -170, 340, 340, 30, P(WHITE))
        rrect(c, -170, -170, 340, 100, 30, P(RED))
        c.drawRect(skia.Rect.MakeXYWH(-170, -100, 340, 30), P(RED))
        for sg in (-1, 1):
            rrect(c, sg * 90 - 12, -200, 24, 70, 12, P("#7A8794"))
        text(c, "SATU HARI", 0, 60, 70, INK, "anton")
        c.restore()
    # anak thinking, bottom-left
    fa = eo(prog(t, 29.06, 0.4))
    figure(c, 290, 1300, 1.35 * pop(t, 29.06, 0.45), "anak", smile=0.35 + 0.4 * prog(t, 34.14, 0.4),
           pose="think", t=t, look=(1, -1), bob=3 * math.sin(t * 2))
    bulb_icon(c, 300, 620, 70 * pop(t, 29.88, 0.4), 1, 0.7 + 0.3 * math.sin(t * 8))
    # thought bubble with Mak <-> kami hearts
    ba = eo(prog(t, 30.92, 0.4))
    bs = pop(t, 30.92, 0.45)
    if bs > 0.01:
        c.save()
        c.translate(660, 560)
        c.scale(bs, bs)
        c.translate(-660, -560)
        thought_cloud(c, 660, 560, 720, 560, ba, tail=(360, 900))
        mx, kx, yy = 470, 850, 560
        flip = eo(prog(t, 34.14, 0.5))
        head_mak(c, mx, yy, 78, smile=0.6 + 0.4 * flip, closed=1.0 if flip > 0.5 else 0.0, t=t)
        head_anak(c, kx, yy, 72, smile=0.9, look=(-1, 0))
        text(c, "MAK", mx, yy + 205, 46, "#6E4192", "anton")
        text(c, "KAMI", kx, yy + 135, 46, SHIRT_D, "anton")
        # arrow + travelling hearts; direction flips on "kami pula"
        d = 1 - 2 * flip  # 1: Mak -> kami, -1: kami -> Mak
        ax0, ax1 = mx + 110, kx - 110
        arc = skia.Path().moveTo(ax0, yy - 20).quadTo((ax0 + ax1) / 2, yy - 150, ax1, yy - 20)
        c.drawPath(arc, P("#D8C7E8", 1, stroke=10))
        tipx = ax1 if d > 0 else ax0
        sg = 1 if d > 0 else -1
        c.drawPath(skia.Path().moveTo(tipx, yy - 20).lineTo(tipx - sg * 34, yy - 52).lineTo(tipx - sg * 6, yy - 62).close(),
                   P("#D8C7E8"))
        for k in range(3):
            f = ((t * 0.55 + k / 3) % 1.0)
            ff = f if d > 0 else 1 - f
            hxp = (1 - ff) ** 2 * ax0 + 2 * (1 - ff) * ff * (ax0 + ax1) / 2 + ff ** 2 * ax1
            hyp = (1 - ff) ** 2 * (yy - 20) + 2 * (1 - ff) * ff * (yy - 150) + ff ** 2 * (yy - 20)
            heart(c, hxp, hyp - 16, 26, PINK, math.sin(math.pi * f))
        c.restore()
    if t >= 34.14:
        text(c, "GILIRAN KAMI!", 690, 1040, 84 * pop(t, 34.14), YELLOW, "anton", stroke=12, shadow=1, glow=GOLD)


def s_kejutan(c, t):  # 35.7 - 41.4  "Lalu dia buat satu kejutan, sebuah hadiah istimewa..."
    e = env(t)
    gy = 1180
    ground(c, gy)
    shake = 0
    if t >= 37.42:
        shake = 6 * math.sin(t * 40) * decay(t, 37.42, 3)
    sc = pop(t, 36.05, 0.5)
    lid = 0.06 * eo(prog(t, 40.76, 0.6)) + 0.02 * abs(math.sin(t * 6)) * prog(t, 39.06, 0.3)
    glow = 0.3 * prog(t, 38.74, 0.6) + 0.4 * prog(t, 40.76, 0.6)
    gift_box(c, CX, gy, 520 * sc, lid=lid, shake=shake, glow=glow)
    figure(c, CX - 380, gy, 1.2 * pop(t, 36.4, 0.4), "anak", smile=0.95, pose="wave", t=t, open_=0.5)
    if t >= 37.42:
        title(c, "KEJUTAN!", 300, 190, YELLOW, 37.42, t, glow=GOLD, stroke=16)
        sparkle_ring(c, CX, gy - 420, 520, 12, t, 37.42, YELLOW, 30)
    if t >= 38.74:
        for k in range(10):
            ang = t * 0.8 + k * 0.63
            sparkle(c, CX + math.cos(ang) * 330, gy - 380 + math.sin(ang) * 220, 18 + 8 * math.sin(t * 5 + k),
                    "#FFF1C2", 0.8 * prog(t, 38.74, 0.4), t * 70)
        text(c, "HADIAH ISTIMEWA", CX, 470, 84 * pop(t, 39.06), WHITE, "anton", stroke=10, shadow=1)
    float_hearts(c, CX + 330, gy - 300, 120, t, 40.4, n=6, size=36)


def s_produk(c, t):  # 41.4 - 47.42  "Mesin basuh dan pengering Coway, supaya ... lebih mudah"
    e = env(t)
    k = eo(prog(t, 41.56, 0.7))
    rays(c, CX, 760, 20, 1300, t * 18, TEAL, 0.3 + 0.2 * e)
    # the box opens and falls away as the machine rises
    ba = 1 - prog(t, 41.9, 0.5)
    gift_box(c, CX, 1180 + 200 * eo(prog(t, 41.9, 0.6)), 520, lid=0.06 + 2.5 * eo(prog(t, 41.56, 0.6)),
             lid_rot=60 * prog(t, 41.56, 0.6), a=ba, glow=0.6 * ba)
    rise = 1 - k
    spin = eo(prog(t, 44.74, 0.4))
    washer(c, CX, 760 + 300 * rise, 760 * (0.55 + 0.45 * eob(prog(t, 41.56, 0.6))) * (1 + 0.012 * math.sin(t * 2)),
           img="front", alpha=k, glow=TEAL, glow_a=0.55 + 0.3 * e, spin=spin, t=t)
    title(c, "MESIN BASUH", 180, 120, WHITE, 42.34, t, glow=TEAL)
    title(c, "& PENGERING", 300, 96, YELLOW, 42.82, t, glow=GOLD)
    if t >= 43.24:
        text(c, "COWAY", CX, 1215, 110 * pop(t, 43.24), WHITE, "anton", stroke=12, shadow=1, glow=TEAL,
             alpha=1 - prog(t, 44.5, 0.3))
    # what it does
    chips = [(44.74, "MEMBASUH", "b"), (45.4, "MENGERINGKAN", "w")]
    for i, (t0, lab, ic) in enumerate(chips):
        sc = pop(t, t0, 0.4)
        x = 280 + i * 520
        pill(c, x, 1215, 460, 120, "#0B3B44", 1, sc, border=TEAL)
        if sc > 0.01:
            c.save()
            c.translate(x, 1215)
            c.scale(sc, sc)
            if ic == "b":
                c.drawCircle(-165, 0, 40, P(TEAL))
                bubbles(c, -165, 30, 110, t)
            else:
                c.drawCircle(-175, 0, 40, P("#FF8A5B"))
                wind_icon(c, -175, 0, 60, t)
            text(c, lab, 40 if ic == "b" else 50, 0, 56 if ic == "b" else 46, WHITE, "anton")
            c.restore()
    if t >= 46.64:  # "lebih mudah" stamp
        s = pop(t, 46.64, 0.35)
        c.save()
        c.translate(790, 430)
        c.rotate(-8)
        c.scale(s, s)
        rrect(c, -220, -70, 440, 140, 30, P(YELLOW))
        c.drawPath(check_path(-160, 0, 64), P(INK, 1, stroke=16))
        text(c, "LEBIH MUDAH", 35, 0, 58, INK, "anton")
        c.restore()


def s_senyum(c, t):  # 47.42 - 50.36  "Mak tersenyum. Bukan kerana harga hadiah itu"
    soft_circle(c, CX, 640, 620, "#FFD0DD", 0.45)
    rays(c, CX, 640, 16, 1100, t * 10, "#FFE2EA", 0.2)
    zs = pop(t, 47.42, 0.5)
    c.save()
    mak_bust(c, CX - 120 * eo(prog(t, 48.54, 0.5)), 620, 200 * zs, smile=1.0, closed=1.0, t=t, open_=0.45,
             tears=0.6 * prog(t, 47.9, 0.6))
    c.restore()
    sparkle_ring(c, CX, 600, 430, 10, t, 47.86, "#FFE9A8", 26)
    # price tag, crossed out
    ta = pop(t, 49.58, 0.45)
    swing = 14 * math.sin(t * 5) * decay(t, 49.58, 1.5)
    price_tag(c, 830, 330, 260 * ta, 1, rot=-12 + swing)
    big_x(c, 830, 330, 120, prog(t, 49.86, 0.3))
    if t >= 49.86:
        text(c, "BUKAN HARGANYA", 800, 510, 54 * pop(t, 49.86), WHITE, "anton", stroke=8, shadow=1)


def s_kasih(c, t):  # 50.36 - 57.48  "Tetapi kerana anak ... kini sudah mampu menjaga keselesaannya pula"
    e = env(t)
    gy = 1220
    # big heart fills on "penuh kasih sayang"
    fill = eo(prog(t, 53.6, 1.2))
    hs = 330 * pop(t, 50.6, 0.6) * (1 + 0.04 * math.sin(t * 7) * fill)
    hp = heart_path(CX, 560, hs)
    c.drawPath(hp, P(PINK, 0.15))
    c.drawPath(hp, P(PINK, 0.8, stroke=12))
    if fill > 0:
        c.save()
        c.clipPath(hp, doAntiAlias=True)
        lvl = 560 + hs * 0.95 - fill * hs * 2.0
        wv = skia.Path().moveTo(CX - hs * 1.2, lvl)
        for i in range(31):
            wv.lineTo(CX - hs * 1.2 + i * hs * 2.4 / 30, lvl + math.sin(i * 0.6 + t * 5) * 10)
        wv.lineTo(CX + hs * 1.2, 560 + hs * 1.2).lineTo(CX - hs * 1.2, 560 + hs * 1.2).close()
        c.drawPath(wv, P(PINK, 0.85))
        c.restore()
        soft_circle(c, CX, 560, hs * 1.3, PINK, 0.35 * fill)
    ground(c, gy)
    # anak grown up beside Mak; the small child he once was fades away
    ghost = eo(prog(t, 52.62, 0.4)) * (1 - eo(prog(t, 53.9, 0.6)))
    figure(c, CX + 170, gy, 0.85, "kecil", smile=0.9, t=t, alpha=0.5 * ghost, flip=True)
    figure(c, CX - 160, gy, 1.45 * pop(t, 50.36, 0.45), "mak", smile=0.9, closed=1.0 if t > 51.0 else 0,
           t=t, bob=2 * math.sin(t * 2))
    hug = t >= 55.56
    figure(c, CX + 170, gy, 1.5 * pop(t, 51.52, 0.45), "anak", smile=0.9, closed=1.0 if hug else 0,
           pose="hug" if hug else "down", flip=True, t=t, look=(-1, 0))
    float_hearts(c, CX, 520, 300, t, 54.18, n=7, size=34, colr=WHITE)
    if t >= 56.48:
        sparkle_ring(c, CX, 760, 520, 12, t, 56.48, YELLOW, 26)
        text(c, "KINI GILIRAN ANAK", CX, 180, 86 * pop(t, 55.4), YELLOW, "anton", stroke=12, shadow=1, glow=GOLD)
    elif t >= 55.4:
        text(c, "KINI GILIRAN ANAK", CX, 180, 86 * pop(t, 55.4), YELLOW, "anton", stroke=12, shadow=1, glow=GOLD)


def s_pilihan(c, t):  # 57.48 - 62.1  "Coway menawarkan pilihan ... untuk keperluan keluarga anda"
    e = env(t)
    rays(c, CX, 720, 20, 1300, t * 15, TEAL, 0.25 + 0.2 * e)
    title(c, "COWAY", 200, 150, WHITE, 57.48, t, glow=TEAL)
    title(c, "PILIHAN MESIN BASUH", 330, 74, YELLOW, 58.62, t, stroke=10)
    title(c, "& PENGERING", 410, 74, YELLOW, 59.86, t, stroke=10)
    sa = pop(t, 57.7, 0.55)
    washer(c, CX - 170, 820, 560 * sa, "side", glow=TEAL, glow_a=0.45)
    washer(c, CX + 190, 840, 520 * pop(t, 59.04, 0.55), "front", glow=TEAL, glow_a=0.35)
    fs = pop(t, 61.22, 0.45)
    card(c, CX, 1215, 620, 170, 1, fs, bg=WHITE, bg_a=0.12)
    if fs > 0.01:
        c.save()
        c.translate(CX, 1215)
        c.scale(fs, fs)
        family_icon(c, -190, 52, 200)
        text(c, "KELUARGA ANDA", 105, 0, 58, WHITE, "anton")
        c.restore()


def model_card(c, t, y, t0, kg_times, labels, kgs, imgs, active):
    sc = pop(t, t0, 0.42)
    if sc <= 0.01:
        return
    c.save()
    c.translate(CX, y)
    c.scale(sc, sc)
    card(c, 0, 0, 960, 420, 1, 1, bg=TEAL if active else WHITE, bg_a=0.18 if active else 0.08,
         border=TEAL if active else WHITE, border_a=0.95 if active else 0.3)
    n = len(imgs)
    hh = 340 if n == 1 else 290
    for i, im in enumerate(imgs):
        ix = -260 + (i - (n - 1) / 2) * 200
        washer(c, ix, 0, hh, im, shadow=False, glow=TEAL if active else None, glow_a=0.3)
        if n > 1:
            text(c, "WASHER" if i == 0 else "DRYER", ix, 168, 30, "#BFE9E5", "black")
    text(c, labels, 170, -95, 64, WHITE, "anton", stroke=8)
    tx = 170
    parts = []
    for i, kg in enumerate(kgs):
        parts.append((kg, kg_times[i]))
    total = sum(tw(p[0], 110) for p in parts) + (len(parts) - 1) * tw(" + ", 80)
    x = tx - total / 2
    for i, (kg, tk) in enumerate(parts):
        wdt = tw(kg, 110)
        text(c, kg, x + wdt / 2, 45, 110, YELLOW, "anton", stroke=10, scale=pop(t, tk, 0.35), glow=GOLD if active else None)
        x += wdt
        if i < len(parts) - 1:
            pw = tw(" + ", 80)
            text(c, "+", x + pw / 2, 45, 90, WHITE, "anton", alpha=prog(t, tk, 0.2))
            x += pw
    c.restore()


def s_model(c, t):  # 62.1 - 70.6  three models
    title(c, "PILIH YANG SESUAI", 200, 88, WHITE, 62.1, t, stroke=10, d=0.35)
    model_card(c, t, 560, 62.39, [62.66], "WASHER", ["12KG"], ["front"], 62.39 <= t < 63.6)
    model_card(c, t, 1030, 63.6, [64.4, 65.7], "WASHER + DRYER", ["12KG", "9KG"], ["front", "front"],
               63.6 <= t < 66.9)
    model_card(c, t, 1500, 66.9, [68.18, 69.56], "WASHER + DRYER", ["10KG", "6KG"], ["front", "front"], t >= 66.9)


def s_servis(c, t):  # 70.6 - 75.44  free installation, official warranty, trusted service
    e = env(t)
    washer(c, CX, 450, 540 * pop(t, 70.6, 0.5), "side", glow=TEAL, glow_a=0.5 + 0.2 * e)
    rows = [(70.89, "PEMASANGAN", "PERCUMA", wrench_icon), (71.72, "WARANTI RASMI", "COWAY", shield_icon),
            (73.0, "SERVIS SELEPAS JUALAN", "YANG DIPERCAYAI", headset_icon)]
    for i, (t0, l1, l2, ic) in enumerate(rows):
        y = 940 + i * 250
        sc = pop(t, t0, 0.42)
        if sc <= 0.01:
            continue
        c.save()
        c.translate(CX, y)
        c.scale(sc, sc)
        card(c, 0, 0, 940, 210, 1, 1, bg=WHITE, bg_a=0.1)
        c.drawCircle(-370, 0, 72, P("#0B3B44"))
        ic(c, -370, 0, 110)
        text(c, l1, -250, -38, 58, WHITE, "anton", align="l")
        text(c, l2, -250, 40, 58, YELLOW, "anton", align="l")
        ck = prog(t, t0 + 0.25, 0.3)
        c.drawCircle(380, 0, 44, P(TEAL, ck))
        c.drawPath(partial(check_path(380, 0, 46), eo(ck)), P(WHITE, 1, stroke=11))
        c.restore()


def s_ingat(c, t):  # 75.44 - 84.4  "Ingat... pengorbanan seorang ibu ... sedikit keselesaan untuknya"
    e = env(t)
    title(c, "INGAT", 230, 170, WHITE, 75.44, t, glow="#FFC0D0")
    # balance scale: Mak's sacrifice (heavy heart) vs our small gift
    gift = eo(prog(t, 81.86, 0.6))
    tilt = (12 - 3 * gift) * eo(prog(t, 78.44, 0.8)) + math.sin(t * 2) * 0.8
    sa = pop(t, 76.1, 0.5)
    c.save()
    c.translate(CX, 1200)
    c.scale(sa, sa)
    rrect(c, -120, -30, 240, 40, 20, P("#C9A6D8"))
    rrect(c, -18, -560, 36, 540, 14, P("#C9A6D8"))
    c.drawCircle(0, -570, 34, P(YELLOW))
    c.save()
    c.translate(0, -560)
    c.rotate(-tilt)
    rrect(c, -380, -12, 760, 24, 12, P("#E5CFF0"))
    c.restore()
    for k, sg in enumerate((-1, 1)):
        ang = math.radians(-tilt)
        px = sg * 360 * math.cos(ang)
        py = -560 + sg * 360 * math.sin(ang)
        c.drawLine(px, py, px - 110, py + 180, P("#E5CFF0", 0.9, stroke=5))
        c.drawLine(px, py, px + 110, py + 180, P("#E5CFF0", 0.9, stroke=5))
        pan = skia.Path().moveTo(px - 150, py + 180).quadTo(px, py + 270, px + 150, py + 180).close()
        c.drawPath(pan, P("#E5CFF0"))
        if sg < 0:  # Mak's sacrifice
            hsz = 120 * pop(t, 78.44, 0.5) * (1 + 0.05 * math.sin(t * 6))
            heart(c, px, py + 110, hsz, PINK, 1, glow=True)
            text(c, "PENGORBANAN", px, py + 330, 50 * pop(t, 78.44), WHITE, "anton", stroke=8)
            text(c, "SEORANG IBU", px, py + 390, 50 * pop(t, 79.12), WHITE, "anton", stroke=8)
        else:
            if gift > 0:
                gift_box(c, px, py + 185 - 260 * (1 - eo(prog(t, 81.86, 0.5))), 140, a=gift, glow=0.3 * gift)
                heart(c, px + 80, py + 40, 30 * pop(t, 83.0), PINK, 1)
            text(c, "SEDIKIT", px, py + 330, 50 * pop(t, 82.46), WHITE, "anton", stroke=8)
            text(c, "KESELESAAN", px, py + 390, 50 * pop(t, 83.0), YELLOW, "anton", stroke=8)
    c.restore()


def chat_icon(c, x, y, s, colr=INK, dots=WHITE):
    rrect(c, x - 0.5 * s, y - 0.38 * s, s, 0.72 * s, 0.22 * s, P(colr))
    c.drawPath(skia.Path().moveTo(x - 0.28 * s, y + 0.3 * s).lineTo(x - 0.38 * s, y + 0.55 * s)
               .lineTo(x - 0.02 * s, y + 0.32 * s).close(), P(colr))
    for k in (-1, 0, 1):
        c.drawCircle(x + k * 0.24 * s, y - 0.02 * s, 0.08 * s, P(dots))


def phone_icon(c, x, y, s, colr=TEAL):
    rrect(c, x - 0.3 * s, y - 0.5 * s, 0.6 * s, s, 0.12 * s, P(colr))
    rrect(c, x - 0.22 * s, y - 0.38 * s, 0.44 * s, 0.7 * s, 0.05 * s, P("#0B3B44"))
    c.drawCircle(x, y + 0.42 * s, 0.05 * s, P("#0B3B44"))


CONTACT_T = 90.5
HANDLE = "@epyxcoway"
PHONE = "011-5110 9343"


def s_akhir(c, t):  # 84.4 - end  "Coway. Lebih bersih ... Kerana Mak layak untuk bahagia" + contact card
    e = env(t)
    rays(c, CX, 640, 22, 1300, t * 14, "#5FF0E0", 0.3 + 0.2 * e)
    title(c, "COWAY", 170, 170, WHITE, 84.66, t, glow=TEAL)
    shrink = eio(prog(t, CONTACT_T, 0.6))
    washer(c, CX, lerp(610, 560, shrink),
           640 * lerp(1.0, 0.82, shrink) * pop(t, 84.5, 0.5) * (1 + 0.012 * math.sin(t * 2)), "side",
           glow="#5FF0E0", glow_a=0.55 + 0.25 * e)
    out = eo(prog(t, CONTACT_T, 0.35))  # slogan block gives way to the contact card
    if out < 0.999:
        layer = out > 0.001
        if layer:
            c.saveLayerAlpha(None, int((1 - out) * 255))
        items = [(85.41, "BERSIH"), (86.08, "MUDAH"), (87.02, "SELESA")]
        for i, (t0, w) in enumerate(items):
            x = 200 + i * 340
            sc = pop(t, t0, 0.4)
            act = t0 <= t < (items[i + 1][0] if i < 2 else 87.9)
            pill(c, x, 1050, 310, 150, YELLOW if act else "#0B3B44", 1, sc, border=YELLOW)
            if sc > 0.01:
                c.save()
                c.translate(x, 1050)
                c.scale(sc, sc)
                text(c, "LEBIH", 0, -36, 40, INK if act else "#BFE9E5", "black")
                text(c, w, 0, 22, 70, INK if act else WHITE, "anton")
                c.restore()
        if t >= 87.9:
            text(c, "KERANA MAK", CX, 1290, 100 * pop(t, 87.9), WHITE, "anton", stroke=12, shadow=1)
            text(c, "LAYAK UNTUK BAHAGIA", CX, 1420, 104 * pop(t, 88.92), YELLOW, "anton", stroke=12, shadow=1,
                 glow=GOLD)
            heart(c, CX + 430, 1290, 44 * pop(t, 89.87), PINK, 1, glow=True)
        if layer:
            c.restore()
    float_hearts(c, CX, 1200, 420, t, 89.9, n=8, size=36)
    if t < CONTACT_T:
        return
    # contact card
    cs = pop(t, CONTACT_T + 0.1, 0.45)
    card(c, CX, 1270, 900, 560, 1, cs, bg="#062A30", bg_a=0.85, border=TEAL, border_a=0.9)
    if cs <= 0.01:
        return
    c.save()
    c.translate(CX, 1270)
    c.scale(cs, cs)
    hs = pop(t, CONTACT_T + 0.3, 0.4)
    pill(c, 0, -170, 640, 130, YELLOW, 1, hs)
    if hs > 0.01:
        c.save()
        c.translate(0, -170)
        c.scale(hs, hs)
        chat_icon(c, -235, -4, 70)
        text(c, "DM SAYA SEKARANG", 40, 0, 62, INK, "anton")
        c.restore()
    s1 = pop(t, CONTACT_T + 0.6, 0.4)
    if s1 > 0.01:
        c.save()
        c.translate(0, 5)
        c.scale(s1, s1)
        f = font("black", 76)
        wdt = f.measureText(HANDLE)
        c.drawCircle(-wdt / 2 - 55, 0, 38, P(TEAL))
        text(c, "@", -wdt / 2 - 55, -3, 52, "#062A30", "black")
        text(c, HANDLE, 25, 0, 76, WHITE, "black", stroke=8, shadow=1)
        c.restore()
    s2 = pop(t, CONTACT_T + 0.9, 0.4)
    if s2 > 0.01:
        c.save()
        c.translate(0, 145)
        c.scale(s2, s2)
        f = font("anton", 96)
        wdt = f.measureText(PHONE)
        phone_icon(c, -wdt / 2 - 50, 0, 80)
        text(c, PHONE, 25, 0, 96, YELLOW, "anton", stroke=10, shadow=1, glow=GOLD)
        c.restore()
    c.restore()
    tk = CONTACT_T + 1.5  # tap ripple on the DM button, repeating
    if t >= tk:
        k = ((t - tk) % 1.6) / 1.0
        if k <= 1:
            c.drawCircle(CX + 200, 1110, 30 + 140 * eo(k), P(WHITE, 0.5 * (1 - k), stroke=8))


SCENES = [
    (0.0, 1.15, s_title), (1.15, 4.6, s_soalan), (4.6, 12.84, s_siapa), (12.84, 15.98, s_besar),
    (15.98, 23.08, s_kerja), (23.08, 27.9, s_penat), (27.9, 35.7, s_fikir), (35.7, 41.4, s_kejutan),
    (41.4, 47.42, s_produk), (47.42, 50.36, s_senyum), (50.36, 57.48, s_kasih), (57.48, 62.1, s_pilihan),
    (62.1, 70.6, s_model), (70.6, 75.44, s_servis), (75.44, 84.4, s_ingat), (84.4, DUR + 1, s_akhir),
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
    out_dir = os.path.join(PROJ, "output")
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
