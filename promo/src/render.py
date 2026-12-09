#!/usr/bin/env python3
"""Render the Coway "Jom Trade-In" promo (1080x1920, 30 fps), pop-art comic style,
every picture timed to the voiceover's words (captions.json / events.py).

    python3 promo/src/render.py                      # full render -> promo/output/_video_only.mp4
    python3 promo/src/render.py --still 24.9 a.png   # one frame
    python3 promo/src/render.py --sheet a.png 0.5 3.5 ...   # contact sheet of several frames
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
from scipy import ndimage

from events import BIG, DUR, HIT, PARADE, SCENE_T

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
W, H, FPS = 1080, 1920, 30
NFRAMES = int(round(DUR * FPS))
CX = W / 2


# ================================================================== colour / easing
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def col(h, a=1.0):
    r, g, b = hx(h) if isinstance(h, str) else h
    return skia.ColorSetARGB(int(255 * max(0, min(1, a))), int(r), int(g), int(b))


def mix(c1, c2, f):
    a = hx(c1) if isinstance(c1, str) else c1
    b = hx(c2) if isinstance(c2, str) else c2
    f = max(0.0, min(1.0, f))
    return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


INK = "#1B0A3C"
WHITE = "#FFFFFF"
YELLOW = "#FFE600"
LIME = "#C6FF1A"
MAGENTA = "#FF2BD6"
CYAN = "#19E3FF"
PURPLE = "#6A1BFF"
RED = "#FF2E4D"
ORANGE = "#FF8A1F"
GREEN = "#2BE07A"


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, t0, d):
    return clamp((t - t0) / d) if d > 0 else float(t >= t0)


def eo(x):
    return 1 - (1 - x) ** 3


def eio(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eob(x, s=2.2):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def pop(t, t0, d=0.32, s=2.2):
    return eob(prog(t, t0, d), s) if t >= t0 else 0.0


def slam(t, t0, d=0.2, big=2.4):
    """Scale for a stamp that drops from big onto the page and settles with a small bounce."""
    if t < t0:
        return 0.0
    x = (t - t0) / d
    if x < 1:
        return big + (1 - big) * x ** 2
    return 1 + 0.08 * math.exp(-(x - 1) * 1.2) * math.sin((x - 1) * 4.5)


def decay(t, t0, k=8.0):
    return math.exp(-(t - t0) * k) if t >= t0 else 0.0


def fade(t, t0, t1, fi=0.15, fo=0.15):
    return min(prog(t, t0, fi), 1 - prog(t, t1 - fo, fo))


def wob(t, f=1.0, a=1.0, ph=0.0):
    return math.sin(t * f * 2 * math.pi + ph) * a


# ================================================================== fonts / text
FONT_FILES = {"anton": "Anton-Regular.ttf", "black": "Poppins-Black.ttf", "xb": "Poppins-ExtraBold.ttf",
              "bold": "Poppins-Bold.ttf"}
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


def P(colr, a=1.0, stroke=0, blur=0):
    p = skia.Paint(AntiAlias=True, Color=col(colr, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def tw(s, size, fnt="black"):
    return font(fnt, size).measureText(s)


def ct(c, s, x, y, size, fill=WHITE, fnt="black", ow=None, outline=INK, shadow=1.0, alpha=1.0, scale=1.0,
       rot=0.0, skew=-0.12, grad=None, glow=None, maxw=None, align="c", track=0.0):
    """Comic text: chunky ink outline, solid offset shadow, optional gradient fill."""
    if alpha <= 0.004 or scale <= 0.003:
        return 0
    f = font(fnt, size)
    w = f.measureText(s)
    if maxw and w * scale > maxw:
        scale = maxw / w
    m = f.getMetrics()
    base = -(m.fAscent + m.fDescent) / 2
    ox = -w / 2 if align == "c" else (0 if align == "l" else -w)
    ow = size * 0.16 if ow is None else ow
    c.save()
    c.translate(x, y)
    if rot:
        c.rotate(rot)
    c.scale(scale, scale)
    if skew:
        c.skew(skew, 0)
    if glow:
        c.drawString(s, ox, base, f, P(glow, 0.9 * alpha, blur=size * 0.25))
    if shadow:
        dx, dy = size * 0.045, size * 0.075
        c.drawString(s, ox + dx, base + dy, f, P(outline, alpha * shadow, stroke=ow))
        c.drawString(s, ox + dx, base + dy, f, P(outline, alpha * shadow))
    if ow:
        c.drawString(s, ox, base, f, P(outline, alpha, stroke=ow))
    p = P(fill, alpha)
    if grad:
        p.setShader(skia.GradientShader.MakeLinear(
            [skia.Point(0, base - size * 0.72), skia.Point(0, base + size * 0.05)],
            [col(grad[0], alpha), col(grad[1], alpha)]))
    c.drawString(s, ox, base, f, p)
    c.restore()
    return w * scale


# ================================================================== shapes
def rrect(c, x, y, w, h, r, paint):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r), paint)


def soft_circle(c, x, y, r, colr, a):
    if a <= 0.003 or r <= 0:
        return
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(
        skia.Point(x, y), r, [col(colr, a), col(colr, a * 0.35), col(colr, 0)], [0, 0.45, 1]))
    c.drawCircle(x, y, r, p)


def burst_path(x, y, r, n=14, seed=1, inner=0.7, rot=0.0, jag=0.2):
    rng = np.random.default_rng(seed)
    jo = rng.uniform(0, jag, n)
    ji = rng.uniform(-0.06, 0.06, n)
    p = skia.Path()
    for i in range(2 * n):
        ang = math.radians(rot) + i * math.pi / n
        rr = r * (1 + jo[i // 2]) if i % 2 == 0 else r * (inner + ji[i // 2])
        px, py = x + math.cos(ang) * rr, y + math.sin(ang) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    return p


def burst(c, x, y, r, fill, n=14, seed=1, inner=0.7, rot=0.0, scale=1.0, alpha=1.0, ow=10, shadow=True,
          grad=None, jag=0.2):
    if scale <= 0.003 or alpha <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.scale(scale, scale)
    p = burst_path(0, 0, r, n, seed, inner, rot, jag)
    if shadow:
        c.save()
        c.translate(r * 0.05, r * 0.07)
        c.drawPath(p, P(INK, alpha))
        c.restore()
    fp = P(fill, alpha)
    if grad:
        fp.setShader(skia.GradientShader.MakeRadial(skia.Point(0, 0), r * 1.1, [col(grad[0], alpha), col(grad[1], alpha)]))
    c.drawPath(p, fp)
    c.drawPath(p, P(INK, alpha, stroke=ow))
    c.restore()


def bubble(c, x, y, w, h, tail=None, fill=WHITE, alpha=1.0, scale=1.0, rot=0.0, ow=9):
    """Speech bubble centred at x,y. tail = (dx, dy) of the tail tip relative to the centre."""
    if scale <= 0.003 or alpha <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(scale, scale)
    p = skia.Path()
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), h * 0.5, h * 0.5))
    if tail:
        tx, ty = tail
        t = skia.Path()
        bx = max(-w * 0.3, min(w * 0.3, tx * 0.4))
        t.moveTo(bx - 34, 0).lineTo(tx, ty).lineTo(bx + 34, 0).close()
        p = skia.Op(p, t, skia.PathOp.kUnion_PathOp)
    c.save()
    c.translate(8, 11)
    c.drawPath(p, P(INK, alpha))
    c.restore()
    c.drawPath(p, P(fill, alpha))
    c.drawPath(p, P(INK, alpha, stroke=ow))
    c.restore()


def pill(c, x, y, s, size, bg, fg=WHITE, rot=0.0, scale=1.0, alpha=1.0, fnt="black", padx=0.55, pady=0.36,
         ow=8, tfg_outline=None, skew=-0.1):
    if scale <= 0.003 or alpha <= 0.004:
        return
    w = tw(s, size, fnt) + size * padx * 2
    h = size * (1 + pady * 2)
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(scale, scale)
    c.skew(skew, 0)
    rrect(c, -w / 2 + 8, -h / 2 + 11, w, h, h * 0.28, P(INK, alpha))
    rrect(c, -w / 2, -h / 2, w, h, h * 0.28, P(bg, alpha))
    rrect(c, -w / 2, -h / 2, w, h, h * 0.28, P(INK, alpha, stroke=ow))
    c.restore()
    ct(c, s, x, y + size * 0.04, size, fg, fnt, ow=size * 0.12 if tfg_outline else 0, outline=tfg_outline or INK,
       shadow=0, alpha=alpha, scale=scale, rot=rot, skew=0)
    return w * scale


def bolt(c, x, y, s, rot=0.0, fill=YELLOW, alpha=1.0):
    if s <= 0.003 or alpha <= 0.004:
        return
    pts = [(-0.15, -1), (0.45, -1), (0.12, -0.2), (0.5, -0.2), (-0.3, 1), (-0.02, 0.1), (-0.42, 0.1)]
    p = skia.Path()
    for i, (px, py) in enumerate(pts):
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    c.save()
    c.translate(0.07, 0.08)
    c.drawPath(p, P(INK, alpha))
    c.restore()
    c.drawPath(p, P(fill, alpha))
    c.drawPath(p, P(INK, alpha, stroke=0.06))
    c.restore()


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


def sparkles(c, t, cx, cy, rx, ry, n=8, seed=3, colr=WHITE, a=1.0, size=26):
    rng = np.random.default_rng(seed)
    for i in range(n):
        ph = rng.uniform(0, 1)
        per = rng.uniform(0.9, 1.6)
        k = ((t / per) + ph) % 1.0
        s = math.sin(k * math.pi)
        x = cx + rng.uniform(-rx, rx)
        y = cy + rng.uniform(-ry, ry)
        sparkle(c, x, y, size * s * rng.uniform(0.6, 1.2), colr, a * s, rot=k * 90)


def drop_path(x, y, s):
    p = skia.Path()
    p.moveTo(x, y - s)
    p.cubicTo(x + s * 0.15, y - s * 0.55, x + s * 0.62, y - s * 0.1, x + s * 0.62, y + s * 0.3)
    p.cubicTo(x + s * 0.62, y + s * 0.66, x + s * 0.33, y + s * 0.92, x, y + s * 0.92)
    p.cubicTo(x - s * 0.33, y + s * 0.92, x - s * 0.62, y + s * 0.66, x - s * 0.62, y + s * 0.3)
    p.cubicTo(x - s * 0.62, y - s * 0.1, x - s * 0.15, y - s * 0.55, x, y - s)
    p.close()
    return p


def drop(c, x, y, s, fill="#5FD4FF", a=1.0):
    if a <= 0.01:
        return
    p = drop_path(x, y, s)
    c.drawPath(p, P(fill, a))
    c.drawPath(p, P(INK, a, stroke=max(2, s * 0.14)))
    c.drawCircle(x - s * 0.22, y + s * 0.2, s * 0.13, P(WHITE, a * 0.8))


def rays(c, x, y, n, r, rot, colr, a=1.0, width=0.5):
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
    c.drawPath(p, P(colr, a))


def speed_lines(c, cx, cy, t, a, colr=WHITE, n=46, r0=430, seed=0):
    if a <= 0.01:
        return
    rng = np.random.default_rng(seed + int(t * 15))
    p = skia.Path()
    for _ in range(n):
        ang = rng.uniform(0, 2 * math.pi)
        r1 = r0 * rng.uniform(0.9, 1.5)
        wdt = rng.uniform(0.004, 0.012)
        p.moveTo(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
        p.lineTo(cx + math.cos(ang - wdt) * 1700, cy + math.sin(ang - wdt) * 1700)
        p.lineTo(cx + math.cos(ang + wdt) * 1700, cy + math.sin(ang + wdt) * 1700)
        p.close()
    c.drawPath(p, P(colr, a))


def confetti(c, t, t0, n=80, seed=4, x0=CX, y0=700, spread=1.0):
    if t < t0 or t > t0 + 4:
        return
    rng = np.random.default_rng(seed)
    cols = [YELLOW, MAGENTA, CYAN, LIME, WHITE, ORANGE]
    dt = t - t0
    for i in range(n):
        ang = rng.uniform(-math.pi, 0)
        v = rng.uniform(700, 1700) * spread
        vx, vy = math.cos(ang) * v * 0.8, math.sin(ang) * v
        x = x0 + vx * dt * math.exp(-dt * 0.6)
        y = y0 + vy * dt + 900 * dt * dt
        if y > H + 50:
            continue
        c.save()
        c.translate(x, y)
        c.rotate(rng.uniform(0, 360) + dt * rng.uniform(200, 700))
        c.scale(1, abs(math.cos(dt * rng.uniform(4, 9))) + 0.15)
        c.drawRect(skia.Rect.MakeXYWH(-9, -14, 18, 28), P(cols[i % len(cols)], clamp(3.5 - dt)))
        c.restore()


def coin(c, x, y, r, flip=1.0, a=1.0):
    if a <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.scale(max(0.08, abs(flip)), 1)
    c.drawCircle(0, 0, r, P("#E0A100", a))
    c.drawCircle(0, -r * 0.06, r * 0.92, P("#FFD23F", a))
    c.drawCircle(0, -r * 0.06, r * 0.7, P("#FFB300", a, stroke=r * 0.08))
    c.drawCircle(0, 0, r, P(INK, a, stroke=r * 0.12))
    c.restore()
    if abs(flip) > 0.4:
        ct(c, "RM", x, y - r * 0.04, r * 0.62, "#B37400", "black", ow=0, shadow=0, alpha=a, scale=abs(flip), skew=0)


def coin_rain(c, t, t0, n=16, seed=8, dur=2.2):
    if t < t0 or t > t0 + dur + 1:
        return
    rng = np.random.default_rng(seed)
    for i in range(n):
        st = t0 + rng.uniform(0, dur * 0.5)
        if t < st:
            continue
        dt = t - st
        x = rng.uniform(80, W - 80) + wob(dt, 0.6, 30, i)
        y = -80 + dt * dt * 900 + rng.uniform(0, 200) * 0
        if y > H + 80:
            continue
        coin(c, x, y, rng.uniform(34, 52), math.cos(dt * rng.uniform(6, 11)), 1.0)


def check_path(x, y, s):
    return skia.Path().moveTo(x - 0.5 * s, y).lineTo(x - 0.12 * s, y + 0.38 * s).lineTo(x + 0.55 * s, y - 0.4 * s)


def partial(path, f):
    if f >= 1:
        return path
    pm = skia.PathMeasure(path, False)
    d = skia.Path()
    if f > 0:
        pm.getSegment(0, pm.getLength() * f, d, True)
    return d


def cloud(c, x, y, s, fill=WHITE, a=1.0, ow=8):
    circles = [(-0.55, 0.1, 0.38), (-0.2, -0.18, 0.48), (0.28, -0.1, 0.42), (0.6, 0.14, 0.32), (0.05, 0.18, 0.42)]
    for dx, dy, r in circles:
        c.drawCircle(x + dx * s, y + dy * s, r * s + ow, P(INK, a))
    for dx, dy, r in circles:
        c.drawCircle(x + dx * s, y + dy * s, r * s, P(fill, a))


def moon(c, x, y, r, a=1.0):
    p1 = skia.Path()
    p1.addCircle(x, y, r)
    p2 = skia.Path()
    p2.addCircle(x + r * 0.45, y - r * 0.3, r * 0.85)
    p = skia.Op(p1, p2, skia.PathOp.kDifference_PathOp)
    soft_circle(c, x, y, r * 2.6, "#FFF2A8", 0.35 * a)
    c.drawPath(p, P("#FFF2A8", a))
    c.drawPath(p, P(INK, a, stroke=7))


def star(c, x, y, r, a, colr="#FFF6C8"):
    sparkle(c, x, y, r, colr, a)


def face(c, x, y, r, mood="sad", t=0.0, a=1.0):
    c.drawCircle(x + r * 0.06, y + r * 0.08, r, P(INK, a))
    c.drawCircle(x, y, r, P("#FFD84A", a))
    c.drawCircle(x, y, r, P(INK, a, stroke=r * 0.07))
    if mood == "sad":
        for sx in (-1, 1):
            c.drawCircle(x + sx * r * 0.33, y - r * 0.12, r * 0.1, P(INK, a))
            c.drawLine(x + sx * r * 0.18, y - r * 0.42 + (0 if sx < 0 else 0), x + sx * r * 0.48, y - r * 0.34,
                       P(INK, a, stroke=r * 0.06))
        p = skia.Path().moveTo(x - r * 0.34, y + r * 0.48)
        p.quadTo(x, y + r * 0.2, x + r * 0.34, y + r * 0.48)
        c.drawPath(p, P(INK, a, stroke=r * 0.08))
        dy = (t * 0.6 % 1.0) * r * 0.3
        drop(c, x + r * 0.78, y - r * 0.3 + dy, r * 0.2, "#7FDBFF", a)
    else:  # relaxed: closed eyes + smile
        for sx in (-1, 1):
            p = skia.Path().moveTo(x + sx * r * 0.5, y - r * 0.12)
            p.quadTo(x + sx * r * 0.33, y + r * 0.04, x + sx * r * 0.16, y - r * 0.12)
            c.drawPath(p, P(INK, a, stroke=r * 0.08))
            c.drawCircle(x + sx * r * 0.55, y + r * 0.22, r * 0.13, P("#FF8FB1", a * 0.8))
        p = skia.Path().moveTo(x - r * 0.3, y + r * 0.3)
        p.quadTo(x, y + r * 0.6, x + r * 0.3, y + r * 0.3)
        c.drawPath(p, P(INK, a, stroke=r * 0.08))


# ================================================================== halftone texture
def _halftone():
    img = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(img, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    sp = 26
    p = P(WHITE)
    for j in range(-1, H // sp + 2):
        for i in range(-1, W // sp + 2):
            x = i * sp + (sp / 2 if j % 2 else 0)
            y = j * sp
            g = clamp((x / W * 0.45 + y / H * 0.75) - 0.25, 0, 1)
            r = 1.0 + 10.5 * g ** 1.3
            c.drawCircle(x, y, r, p)
    surf.flushAndSubmit()
    return skia.Image.fromarray(img, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)


HALFTONE = _halftone()
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


def dots(c, colr, a, flip=False, rot=0.0):
    if a <= 0.004:
        return
    p = skia.Paint(AntiAlias=True)
    p.setColorFilter(skia.ColorFilters.Blend(col(colr), skia.BlendMode.kSrcIn))
    p.setAlphaf(a)
    c.save()
    if flip:
        c.translate(W, H)
        c.rotate(180)
    c.drawImage(HALFTONE, 0, 0, SAMP, p)
    c.restore()


def pop_bg(c, t, ray, base, cx=CX, cy=860, n=20, spin=6.0, dot_col=None, dot_a=0.22, flip=False, vig=0.55):
    c.drawColor(col(base))
    rays(c, cx, cy, n, 2400, t * spin, ray, 1.0, 0.5)
    soft_circle(c, cx, cy, 760, WHITE, 0.32)
    dots(c, dot_col or INK, dot_a, flip)
    vignette(c, vig)


def vignette(c, a):
    if a <= 0:
        return
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(
        skia.Point(CX, H * 0.45), H * 0.78, [col(INK, 0), col(INK, 0), col(INK, a)], [0, 0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)


def grad_bg(c, top, bot):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)


# ================================================================== products as stickers
NAMES = ["penapis-air", "penapis-udara", "penapis-udara-lama", "washer-dryer", "massage-chair", "peti-ais",
         "aircond", "set-tilam", "outdoor-filter"]


def _sticker(rgba, white=15, ink=24, grey=False):
    a = rgba[..., 3].astype(np.float32) / 255
    rgb = rgba[..., :3].astype(np.float32) / 255
    if grey:
        g = rgb @ np.array([0.3, 0.59, 0.11], np.float32)
        rgb = np.stack([g * 0.78 + 0.02, g * 0.72 + 0.02, g * 0.72 + 0.04], -1)
    pad = ink + 6
    a = np.pad(a, pad)
    rgb = np.pad(rgb, ((pad, pad), (pad, pad), (0, 0)))
    dist = ndimage.distance_transform_edt(a < 0.5)
    m_ink = np.clip(ink + 0.5 - dist, 0, 1)
    m_wht = np.clip(white + 0.5 - dist, 0, 1)
    out_rgb = np.zeros_like(rgb)
    out_a = m_ink.copy()
    ink_c = np.array(hx(INK), np.float32) / 255
    out_rgb[:] = ink_c
    out_rgb = out_rgb * (1 - m_wht[..., None]) + 1.0 * m_wht[..., None]
    out_rgb = out_rgb * (1 - a[..., None]) + rgb * a[..., None]
    out_a = np.maximum(out_a, a)
    out = np.dstack([out_rgb * 255, out_a * 255]).clip(0, 255).astype(np.uint8)
    return skia.Image.fromarray(out, colorType=skia.kRGBA_8888_ColorType)


def _load_products():
    d = {}
    for n in NAMES:
        arr = np.asarray(Image.open(os.path.join(ROOT, "cutouts", n + ".png")).convert("RGBA")).copy()
        d[n] = {"img": _sticker(arr), "w": arr.shape[1], "h": arr.shape[0],
                "raw": skia.Image.fromarray(arr, colorType=skia.kRGBA_8888_ColorType)}
        if n in ("penapis-air", "peti-ais", "aircond", "penapis-udara-lama"):
            d[n]["grey"] = _sticker(arr, grey=True)
    return d


PROD = _load_products()


def prod_size(name, box):
    pr = PROD[name]
    s = box / max(pr["w"], pr["h"])
    return pr["w"] * s, pr["h"] * s


def draw_prod(c, name, x, y, box, alpha=1.0, rot=0.0, sc=1.0, grey=False, shadow=0.38, sx=1.0, sy=1.0,
              overlay=None):
    """Product sticker centred at x,y, longest side = box px."""
    if alpha <= 0.004 or sc <= 0.003:
        return
    pr = PROD[name]
    img = pr["grey"] if grey else pr["img"]
    iw, ih = img.width(), img.height()
    s = box / max(pr["w"], pr["h"]) * sc
    w, h = iw * s, ih * s
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(sx, sy)
    rect = skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h)
    if shadow:
        p = skia.Paint(AntiAlias=True)
        p.setColorFilter(skia.ColorFilters.Blend(col(INK), skia.BlendMode.kSrcIn))
        p.setAlphaf(shadow * alpha)
        c.drawImageRect(img, rect.makeOffset(box * 0.03 * sc, box * 0.04 * sc), SAMP, p)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(alpha)
    c.drawImageRect(img, rect, SAMP, p)
    if overlay:
        # paint only over the product itself (e.g. rust spots)
        raw = pr["raw"]
        rw, rh = raw.width() * s, raw.height() * s
        rr = skia.Rect.MakeXYWH(-rw / 2, -rh / 2, rw, rh)
        c.saveLayer(rr)
        c.drawImageRect(raw, rr, SAMP, skia.Paint(AntiAlias=True))
        overlay(c, rw, rh)
        c.restore()
    c.restore()


# ================================================================== captions
WORDS = json.load(open(os.path.join(HERE, "captions.json")))


def build_chunks(words):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        brk = (nxt is None or len(cur) >= 3 or w["w"][-1] in ".,?!" or nxt["s"] - w["e"] > 0.3
               or len(txt) + len(nxt["w"]) > 15)
        if brk:
            chunks.append(cur)
            cur = []
    out = []
    starts = [ch[0]["s"] - 0.05 for ch in chunks]
    for i, ch in enumerate(chunks):
        e = ch[-1]["e"] + 0.4
        if i + 1 < len(chunks):
            e = min(max(min(e, starts[i + 1]), ch[-1]["e"]), starts[i + 1])
        out.append((starts[i], e, ch))
    return out


CHUNKS = build_chunks(WORDS)
CAPTION_END = 76.7
CAP_Y = 1495


def clean(w):
    return w["w"].strip(".,?!").upper()


CAPTION_HIDE = [(17.3, 18.45)]


def draw_captions(c, t):
    if t >= CAPTION_END or any(a <= t < b for a, b in CAPTION_HIDE):
        return
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        size = 70
        gap = 22
        f = font("black", size)
        widths = [f.measureText(clean(w)) for w in ch]
        act = [w["s"] - 0.03 <= t < w["e"] + 0.02 for w in ch]
        scs = [1.0 + 0.16 * eob(prog(t, w["s"] - 0.03, 0.16)) if a else 1.0 for w, a in zip(ch, act)]
        total = sum(wd * sc for wd, sc in zip(widths, scs)) + gap * (len(ch) - 1)
        k = min(1.0, 960 / total)
        a_in = eo(prog(t, s, 0.1))
        a_out = 1 - prog(t, e - 0.08, 0.08)
        y = CAP_Y + (1 - a_in) * 26
        c.save()
        c.translate(CX, y)
        c.rotate(-2)
        c.scale(k * (0.85 + 0.15 * eob(prog(t, s, 0.22))), k * (0.85 + 0.15 * eob(prog(t, s, 0.22))))
        c.translate(-CX, -y)
        x = CX - total / 2
        for w, wd, sc, active in zip(ch, widths, scs, act):
            spoken = t >= w["s"] - 0.03
            colr = LIME if active else WHITE
            if "RM" in w["w"] or "PERCUMA" in clean(w):
                colr = YELLOW if active else "#FFF27A"
            ct(c, clean(w), x + wd * sc / 2, y, size, colr, "black", ow=15, shadow=0.9,
               alpha=a_in * a_out * (1 if spoken else 0.8), scale=sc, skew=-0.08)
            x += wd * sc + gap
        c.restore()


# ================================================================== camera shake / flash
def shake(t):
    dx = dy = 0.0
    z = 1.0
    for tb in BIG:
        d = decay(t, tb, 7.5)
        if d > 0.002:
            dx += math.sin(t * 91) * 26 * d
            dy += math.cos(t * 77) * 22 * d
            z += 0.06 * d
    for th in HIT:
        d = decay(t, th, 11)
        if d > 0.002:
            dx += math.sin(t * 83 + th) * 10 * d
            dy += math.cos(t * 71 + th) * 9 * d
            z += 0.025 * d
    return dx, dy, z


def flash(t):
    a = 0.0
    for tb in BIG:
        a = max(a, 0.75 * decay(t, tb, 12))
    for th in HIT:
        a = max(a, 0.22 * decay(t, th, 16))
    return a


def narr_box(c, s, t, t0, x=70, y=205, colr=YELLOW):
    """Comic narration box in the top-left corner."""
    a = eo(prog(t, t0, 0.2))
    if a <= 0:
        return
    size = 46
    w = tw(s, size) + 50
    xx = x - (1 - a) * 300
    c.save()
    c.rotate(-3)
    rrect(c, xx + 7, y + 9, w, 78, 6, P(INK))
    rrect(c, xx, y, w, 78, 6, P(colr))
    rrect(c, xx, y, w, 78, 6, P(INK, stroke=7))
    ct(c, s, xx + w / 2, y + 40, size, INK, "black", ow=0, shadow=0, skew=-0.1)
    c.restore()


# ================================================================== SCENES
DULL = ("#4A3F78", "#2C2452")


def s_air(c, t):  # 0 - 3.2  "Penapis air tersumbat, air keluar pun perlahan"
    pop_bg(c, t, DULL[0], DULL[1], spin=3, dot_a=0.25, vig=0.7)
    narr_box(c, "MASALAH #1", t, 0.05, colr="#FF6B6B")
    jit = wob(t, 9, 3) if t > 0.56 else 0
    s = pop(t, 0.0, 0.4)
    px, py, box = 540 + jit, 860, 820
    draw_prod(c, "penapis-air", px, py, box, grey=True, sc=s, rot=-2 + wob(t, 0.5, 1.2))
    # slow drips from both taps
    if t > 1.3:
        for k, tx in enumerate((px - 128, px + 128)):
            ph = ((t - 1.38 - k * 0.3) / 1.25) % 1.0 if t > 1.38 + k * 0.3 else None
            if ph is None:
                continue
            dy = 120 * ph ** 2.2
            drop(c, tx, py + 370 + dy, 22 * min(1, ph * 4), "#8FB7C9", 1 - ph ** 4)
    # "TERSUMBAT!" red burst
    bs = slam(t, 0.56, 0.18, 2.0)
    burst(c, 300, 520, 175, RED, n=13, seed=5, scale=bs, rot=8)
    ct(c, "TERSUMBAT!", 300, 520, 62, WHITE, scale=bs, rot=-10, maxw=320)
    # stuck loading bar: "PERLAHAN..."
    a = eo(prog(t, 1.38, 0.25))
    if a > 0:
        x0, y0 = 560, 1265
        c.save()
        c.translate(0, (1 - a) * 60)
        rrect(c, x0 + 6, y0 + 8, 420, 64, 32, P(INK, a))
        rrect(c, x0, y0, 420, 64, 32, P(WHITE, a))
        fl = 0.06 + 0.1 * prog(t, 1.38, 1.8)
        rrect(c, x0 + 8, y0 + 8, (420 - 16) * fl, 48, 24, P(RED, a))
        rrect(c, x0, y0, 420, 64, 32, P(INK, a, stroke=7))
        dots_n = int(t * 3) % 4
        ct(c, "PERLAHAN" + "." * dots_n, x0 + 210 - 20, y0 - 48, 50, YELLOW, alpha=a, align="c")
        c.restore()


def rust(t):
    def ov(c, w, h):
        a = eo(prog(t, 4.12, 0.6))
        if a <= 0:
            return
        rng = np.random.default_rng(11)
        p = skia.Paint(AntiAlias=True)
        p.setBlendMode(skia.BlendMode.kSrcATop)
        for i in range(60):
            x = rng.uniform(-w / 2, w / 2)
            y = rng.uniform(-h / 2, h / 2)
            r = rng.uniform(8, 42) * (0.5 + 0.5 * a)
            p.setColor(col(mix("#6E2C0C", "#C2601E", rng.uniform()), 0.8 * a))
            p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, r * 0.18))
            c.drawCircle(x, y, r, p)
    return ov


def s_peti(c, t):  # 3.2 - 6.6  "peti ais dah berkarat, bunyi bising tengah malam"
    night = eo(prog(t, 5.94, 0.4))
    base = mix(DULL[1], "#0A0D2A", night)
    ray = mix("#3B4E78", "#151B45", night)
    pop_bg(c, t, ray, base, spin=3, dot_a=0.25, vig=0.7)
    if night > 0:
        moon(c, 860, 420, 80, night)
        rng = np.random.default_rng(2)
        for i in range(14):
            star(c, rng.uniform(60, 1020), rng.uniform(170, 700), rng.uniform(8, 16),
                 night * (0.5 + 0.5 * math.sin(t * 5 + i)))
    narr_box(c, "MASALAH #2", t, 3.25, colr="#FF6B6B")
    noisy = 4.94 <= t
    jx = (math.sin(t * 97) * 9 + math.sin(t * 61) * 5) if noisy else 0
    jr = math.sin(t * 83) * 1.6 if noisy else 0
    s = pop(t, 3.26, 0.4)
    draw_prod(c, "peti-ais", 540 + jx, 880, 860, grey=True, sc=s, rot=jr, overlay=rust(t))
    bs = slam(t, 4.26, 0.18, 2.0)
    burst(c, 790, 600, 170, ORANGE, n=12, seed=9, scale=bs, rot=4)
    ct(c, "BERKARAT!", 790, 600, 58, WHITE, scale=bs, rot=8, maxw=300)
    if noisy:
        for k, (x, y, s0, word, rot, colr) in enumerate([(230, 700, 4.98, "BZZZT!", -14, YELLOW),
                                                         (830, 1050, 5.5, "KRRRK!", 12, CYAN)]):
            sc = pop(t, s0, 0.25) * (1 + 0.06 * math.sin(t * 40))
            ct(c, word, x, y, 84, colr, scale=sc, rot=rot + wob(t, 6, 3))
        for side in (-1, 1):  # sound arcs
            for i in range(3):
                ph = ((t * 2.2 + i / 3) % 1.0)
                r = 330 + ph * 150
                rect = skia.Rect.MakeXYWH(540 - r, 880 - r, 2 * r, 2 * r)
                p = P(WHITE, (1 - ph) * 0.8, stroke=10)
                c.drawArc(rect, -30 if side > 0 else 150, 60, False, p)
    if night > 0:
        pill(c, 300, 1290, "TENGAH MALAM!", 50, "#2A2F7A", YELLOW, rot=-4, scale=pop(t, 5.94, 0.3))


def s_aircond(c, t):  # 6.6 - 9.9  "aircon pula bocor, bilik panas macam oven"
    heat = eo(prog(t, 8.16, 0.6))
    base = mix(DULL[1], "#B3121F", heat)
    ray = mix("#3B4E78", "#FF5A1F", heat)
    pop_bg(c, t, ray, base, spin=3 + 6 * heat, dot_a=0.25, vig=0.6)
    narr_box(c, "MASALAH #3", t, 6.65, colr="#FF6B6B")
    s = pop(t, 6.66, 0.4)
    ax, ay, box = 540, 600, 900
    draw_prod(c, "aircond", ax, ay, box, grey=True, sc=s, rot=-3)
    # leaking drips + growing puddle
    if t > 7.5:
        rng = np.random.default_rng(3)
        for i in range(9):
            per = rng.uniform(0.55, 0.9)
            st = 7.55 + rng.uniform(0, 0.5)
            if t < st:
                continue
            ph = ((t - st) / per) % 1.0
            x = ax - 330 + rng.uniform(0, 520)
            y = ay + 170 + ph ** 2 * 520
            drop(c, x, y, 24, "#5FD4FF", 1 - ph ** 6)
        pw = 380 * eo(prog(t, 7.6, 1.8))
        c.drawOval(skia.Rect.MakeXYWH(ax - pw / 2 - 40, 1250, pw, 50), P("#5FD4FF", 0.85))
        c.drawOval(skia.Rect.MakeXYWH(ax - pw / 2 - 40, 1250, pw, 50), P(INK, 0.85, stroke=6))
    bs = slam(t, 7.58, 0.18, 2.0)
    burst(c, 820, 360, 150, CYAN, n=12, seed=14, scale=bs)
    ct(c, "BOCOR!", 820, 360, 66, WHITE, scale=bs, rot=-8)
    if heat > 0:
        # heat waves
        for i in range(6):
            x0 = 120 + i * 170
            p = skia.Path()
            for k in range(30):
                yy = 1400 - k * 26 - (t * 160 % 26)
                xx = x0 + math.sin(k * 0.6 + t * 6 + i) * 16
                p.moveTo(xx, yy) if k == 0 else p.lineTo(xx, yy)
            c.drawPath(p, P("#FFD0A0", 0.35 * heat, stroke=6))
        # flames along the bottom
        for i in range(9):
            fx = 60 + i * 120
            fh = (110 + 40 * math.sin(t * 13 + i * 2.1)) * heat
            fp = skia.Path().moveTo(fx - 55, 1420).quadTo(fx - 50, 1420 - fh * 0.6, fx, 1420 - fh)
            fp.quadTo(fx + 50, 1420 - fh * 0.6, fx + 55, 1420).close()
            c.drawPath(fp, P(ORANGE, 0.9))
            c.drawPath(fp, P(INK, 0.9, stroke=6))
        # thermometer
        tx, ty = 930, 980
        rrect(c, tx - 26, ty - 230, 52, 260, 26, P(WHITE, heat))
        lvl = 0.25 + 0.75 * eo(prog(t, 8.3, 1.2))
        rrect(c, tx - 14, ty + 10 - 230 * lvl, 28, 230 * lvl, 14, P(RED, heat))
        c.drawCircle(tx, ty + 40, 46, P(RED, heat))
        rrect(c, tx - 26, ty - 230, 52, 260, 26, P(INK, heat, stroke=7))
        c.drawCircle(tx, ty + 40, 46, P(INK, heat, stroke=7))
        ct(c, "40°C", tx - 10, ty - 285, 54, YELLOW, alpha=heat, rot=6)
        bs2 = slam(t, 8.58, 0.2, 2.2)
        ct(c, "PANAS MACAM", 450, 1080, 74, WHITE, scale=bs2, rot=-5)
        ct(c, "OVEN!", 450, 1190, 150, WHITE, scale=bs2, rot=-5, grad=(YELLOW, ORANGE))


def price_tag(c, x, y, s, rot, label, val, a=1.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    c.drawLine(0, -360, 0, -200, P(INK, a, stroke=8))
    p = skia.Path()
    p.moveTo(-200, -120).lineTo(0, -230).lineTo(200, -120).lineTo(200, 220).lineTo(-200, 220).close()
    c.save()
    c.translate(12, 16)
    c.drawPath(p, P(INK, a))
    c.restore()
    c.drawPath(p, P("#FFE94A", a))
    c.drawPath(p, P(INK, a, stroke=10))
    c.drawCircle(0, -150, 22, P(INK, a))
    c.restore()
    ct(c, label, x + math.sin(math.radians(-rot)) * -10, y - 10 * s, 52 * s, INK, ow=0, shadow=0, rot=rot, alpha=a)
    ct(c, val, x - math.sin(math.radians(rot)) * 90 * s, y + 90 * s, 96 * s, RED, rot=rot, alpha=a, ow=10 * s,
       maxw=360 * s)


def s_mahal(c, t):  # 9.9 - 14.05  "Nak beli baru tapi harga mahal, terpaksa tahan je lagi"
    sad = eo(prog(t, 12.46, 0.4))
    pop_bg(c, t, mix("#7A3BFF", "#4A4A66", sad), mix("#4B1FB0", "#2A2A3A", sad), spin=5 * (1 - sad), dot_a=0.25)
    # price tag swinging, price counting up
    tag_a = 1 - eo(prog(t, 12.3, 0.35))
    if tag_a > 0:
        s = pop(t, 9.96, 0.4)
        rot = 10 * math.sin(t * 3.2) * math.exp(-(t - 9.96) * 0.4)
        k = eio(prog(t, 10.2, 1.66))
        val = int(800 + k * 8199)
        price = f"RM{val:,}"
        drop_y = 160 * eo(prog(t, 12.3, 0.35)) ** 2
        price_tag(c, 540, 760 + drop_y, s * 1.25, rot, "HARGA", price, tag_a)
        bs = slam(t, 11.86, 0.18, 2.4)
        burst(c, 540, 1130 + drop_y, 210, RED, n=16, seed=21, scale=bs, alpha=tag_a)
        ct(c, "MAHAL!!", 540, 1130 + drop_y, 92, YELLOW, scale=bs, rot=-6, alpha=tag_a)
        ct(c, "NAK BELI BARU?", 540, 300, 76, WHITE, scale=pop(t, 9.96, 0.3), rot=-3)
    if sad > 0:
        # rain cloud + sad face
        cy = 560 + (1 - sad) * -300
        cloud(c, 540, cy, 200, "#9AA3B8", sad)
        rng = np.random.default_rng(5)
        for i in range(14):
            ph = (t * 1.6 + rng.uniform()) % 1.0
            x = 420 + rng.uniform(0, 260)
            y = cy + 100 + ph * 280
            c.drawLine(x, y, x - 6, y + 30, P("#7FDBFF", sad * (1 - ph), stroke=6))
        face(c, 540, 960, 190 * pop(t, 12.5, 0.4), "sad", t)
        ct(c, "TAHAN JE LAGI...", 540, 1240, 78, "#C9D3E8", alpha=sad, rot=-3, scale=pop(t, 13.0, 0.3))


def s_tunggu(c, t):  # 14.05 - 18.45  "Eh, tapi tunggu dulu. Ada satu peluang yang boleh ubah semuanya."
    pop_bg(c, t, "#19E3FF", "#7A2BFF", spin=10, dot_col=INK, dot_a=0.2)
    speed_lines(c, CX, 700, t, 0.5 * decay(t, 14.14, 1.5) + 0.25 * decay(t, 15.04, 2), seed=3)
    # EH!?
    s1 = slam(t, 14.14, 0.16, 2.8)
    eh_y = 420 - 150 * eo(prog(t, 15.7, 0.4))
    sm = 1 - 0.35 * eo(prog(t, 15.7, 0.4))
    burst(c, 540, eh_y, 250 * sm, YELLOW, n=16, seed=31, scale=s1, rot=t * 8)
    ct(c, "EH!?", 540, eh_y, 200 * sm, MAGENTA, scale=s1, rot=-8, ow=22 * sm)
    # TUNGGU DULU bubble
    ba = 1 - eo(prog(t, 15.75, 0.25))
    s2 = pop(t, 15.04, 0.3) * ba
    bubble(c, 540, 790, 820, 230, tail=(-200, -170), scale=s2, rot=3)
    ct(c, "TUNGGU DULU!", 540, 790, 96, INK, ow=0, shadow=0, scale=s2, rot=3)
    # golden ticket: "1 PELUANG"
    s3 = pop(t, 15.88, 0.45)
    if s3 > 0:
        c.save()
        c.translate(540, 720)
        c.rotate(-6 + wob(t, 0.6, 2))
        c.scale(s3, s3)
        rays(c, 0, 0, 16, 560, t * 30, "#FFF6A0", 0.4)
        soft_circle(c, 0, 0, 450, "#FFF2A0", 0.6)
        tk = skia.Path()
        tk.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-330, -150, 660, 300), 30, 30))
        for sx in (-330, 330):
            hole = skia.Path()
            hole.addCircle(sx, 0, 44)
            tk = skia.Op(tk, hole, skia.PathOp.kDifference_PathOp)
        c.save()
        c.translate(12, 16)
        c.drawPath(tk, P(INK))
        c.restore()
        gp = skia.Paint(AntiAlias=True)
        gp.setShader(skia.GradientShader.MakeLinear([skia.Point(-330, -150), skia.Point(330, 150)],
                                                     [col("#FFE36B"), col("#FFB300"), col("#FFE36B")]))
        c.drawPath(tk, gp)
        # shine sweep
        sh = ((t - 15.9) * 0.9) % 1.6 - 0.3
        c.save()
        c.clipPath(tk, skia.ClipOp.kIntersect, True)
        c.rotate(20)
        c.drawRect(skia.Rect.MakeXYWH(-500 + sh * 900, -400, 90, 800), P(WHITE, 0.55))
        c.restore()
        c.drawPath(tk, P(INK, stroke=10))
        rrect(c, -270, -110, 540, 220, 18, P("#B37400", 1, stroke=5))
        c.restore()
        ct(c, "1 PELUANG", 540, 690, 108, WHITE, scale=s3, rot=-6 + wob(t, 0.6, 2), grad=(WHITE, "#FFF0B0"),
           maxw=520)
        ct(c, "EMAS!", 540 + 10, 800, 64, MAGENTA, scale=s3, rot=-6 + wob(t, 0.6, 2), ow=8)
        sparkles(c, t, 540, 720, 380, 220, n=10, seed=4)
    # the three problem products turn to colour on "ubah semuanya"
    for i, (name, x, tt) in enumerate([("penapis-air", 220, 17.32), ("peti-ais", 540, 17.5), ("aircond", 860, 17.68)]):
        a = eo(prog(t, 16.3 + i * 0.1, 0.3))
        if a <= 0:
            continue
        flipped = t >= tt
        fl = abs(math.cos(prog(t, tt - 0.12, 0.24) * math.pi)) if tt - 0.12 <= t < tt + 0.12 else 1.0
        y = 1180 + (1 - a) * 300 + wob(t, 0.8, 8, i)
        draw_prod(c, name, x, y, 280, grey=not flipped, sx=fl, alpha=a)
        if flipped:
            sparkles(c, t, x, y, 120, 120, n=4, seed=10 + i, colr=YELLOW, size=30)
    ct(c, "UBAH SEMUANYA!", 540, 1365, 80, LIME, scale=pop(t, 17.32, 0.3), rot=-3)


def curved_arrow(c, x0, y0, x1, y1, lift, f, colr=YELLOW):
    p = skia.Path().moveTo(x0, y0)
    p.quadTo((x0 + x1) / 2, min(y0, y1) - lift, x1, y1)
    seg = partial(p, f)
    c.drawPath(seg, P(INK, 1, stroke=44))
    c.drawPath(seg, P(colr, 1, stroke=26))
    if f >= 0.98:
        ang = math.atan2(y1 - (min(y0, y1) - lift), x1 - (x0 + x1) / 2)
        hp = skia.Path()
        for i, (dx, dy) in enumerate([(30, 0), (-34, -36), (-34, 36)]):
            px = x1 + dx * math.cos(ang) - dy * math.sin(ang)
            py = y1 + dx * math.sin(ang) + dy * math.cos(ang)
            hp.moveTo(px, py) if i == 0 else hp.lineTo(px, py)
        hp.close()
        c.drawPath(hp, P(colr))
        c.drawPath(hp, P(INK, stroke=8))


def s_tradein(c, t):  # 18.45 - 23.9  "Coway, Jom Trade-In! Tukar penapis udara lama, bawa pulang yang baru"
    pop_bg(c, t, "#FF4FD8", "#7A1BFF", spin=12, dot_a=0.22)
    up = eo(prog(t, 20.0, 0.45))
    ty = 700 - 400 * up
    ts = 1 - 0.42 * up
    speed_lines(c, CX, ty, t, 0.45 * decay(t, 19.52, 1.2), seed=6)
    burst(c, 540, ty + 20, 390 * ts, YELLOW, n=18, seed=41, scale=pop(t, 19.5, 0.3), rot=t * 10, grad=(WHITE, YELLOW))
    pill(c, 540, ty - 230 * ts, "COWAY", 62 * ts, WHITE, PURPLE, rot=-4, scale=pop(t, 18.54, 0.3))
    ct(c, "JOM", 540, ty - 95 * ts, 120 * ts, LIME, scale=slam(t, 19.16, 0.15, 2.2), rot=-6, ow=16 * ts)
    ct(c, "TRADE-IN!", 540, ty + 70 * ts, 175 * ts, WHITE, scale=slam(t, 19.52, 0.16, 2.6), rot=-6,
       grad=(WHITE, "#FFE9FB"), ow=22 * ts, maxw=920)
    for side in (-1, 1):
        bs = pop(t, 19.6, 0.3)
        bolt(c, 540 + side * 500 * ts, ty - 150 * ts, 100 * ts * bs, side * 15 + wob(t, 3, 4), YELLOW)
    # old -> new
    oa = eo(prog(t, 20.14, 0.4))
    if oa > 0:
        ox = 270 - (1 - oa) * 600
        dim = 1 - 0.3 * eo(prog(t, 22.84, 0.4))
        draw_prod(c, "penapis-udara-lama", ox, 1000, 470, rot=-5 + wob(t, 0.7, 1.5), alpha=dim)
        pill(c, ox, 1290, "LAMA", 54, "#8A8AA0", WHITE, rot=-6, scale=pop(t, 21.68, 0.3))
    if t > 22.08:
        curved_arrow(c, 380, 760, 700, 760, 170, eo(prog(t, 22.08, 0.4)))
    na = pop(t, 22.84, 0.45)
    if na > 0:
        soft_circle(c, 790, 980, 420, "#FFF6A0", 0.6 * min(1, na))
        rays(c, 790, 980, 14, 470 * min(1, na), -t * 25, WHITE, 0.25)
        draw_prod(c, "penapis-udara", 790, 990, 600, sc=na, rot=4 + wob(t, 0.7, 1.5))
        sparkles(c, t, 790, 980, 230, 300, n=7, seed=9, colr=YELLOW, size=34)
        pill(c, 800, 1300, "BARU!", 66, LIME, INK, rot=5, scale=pop(t, 23.3, 0.3))


def s_harga(c, t):  # 23.9 - 27.62  "Semua produk RM18 je sebulan selama 7 bulan"
    pop_bg(c, t, "#E5FF3A", "#18C8F0", spin=14, dot_a=0.22, dot_col=INK)
    ct(c, "SEMUA PRODUK", 540, 285, 96, WHITE, scale=slam(t, 23.98, 0.16, 2.0), rot=-4)
    coin_rain(c, t, 24.78, n=18)
    speed_lines(c, CX, 760, t, 0.4 * decay(t, 24.78, 1.0), seed=9)
    bs = slam(t, 24.78, 0.18, 3.0)
    burst(c, 540, 760, 400, MAGENTA, n=18, seed=51, scale=bs * (1 + 0.025 * math.sin(t * 8)), rot=-t * 6,
          grad=("#FF7BE6", "#E0109F"), ow=12)
    ct(c, "RM18", 540, 745, 290, WHITE, scale=bs, rot=-7, ow=30, grad=(WHITE, "#FFF27A"))
    ct(c, "JE!", 790, 600, 84, YELLOW, scale=pop(t, 25.9, 0.25), rot=12)
    pill(c, 600, 985, "/ SEBULAN", 70, YELLOW, INK, rot=-5, scale=slam(t, 26.1, 0.16, 1.8))
    # 7 months ribbon + calendar boxes
    ra = slam(t, 26.56, 0.16, 1.8)
    if ra > 0:
        c.save()
        c.translate(540, 1195)
        c.rotate(-3)
        c.scale(ra, ra)
        rib = skia.Path()
        rib.moveTo(-470, -70).lineTo(470, -70).lineTo(430, 0).lineTo(470, 70).lineTo(-470, 70).lineTo(-430, 0).close()
        c.save()
        c.translate(10, 14)
        c.drawPath(rib, P(INK))
        c.restore()
        c.drawPath(rib, P(PURPLE))
        c.drawPath(rib, P(INK, stroke=9))
        c.restore()
        ct(c, "SELAMA 7 BULAN", 540, 1195, 82, WHITE, scale=ra, rot=-3, maxw=820)
    for i in range(7):
        a = pop(t, 26.96 + i * 0.07, 0.25)
        if a <= 0:
            continue
        x = 540 + (i - 3) * 118
        y = 1335
        c.save()
        c.translate(x, y)
        c.scale(a, a)
        rrect(c, -46, -46, 92, 92, 14, P(WHITE))
        rrect(c, -46, -46, 92, 30, 10, P(RED))
        rrect(c, -46, -46, 92, 92, 14, P(INK, stroke=6))
        c.restore()
        ct(c, str(i + 1), x, y + 12, 44, INK, ow=0, shadow=0, scale=a, skew=0)


def parade_scene(idx):
    t0, label, name, tn, trm, ray, base = PARADE[idx]
    ndir = [-1, 1][idx % 2]

    def fn(c, t):
        pop_bg(c, t, ray, base, spin=14 * ndir, dot_a=0.22, flip=idx % 2 == 1)
        lt = t - t0
        # progress dots 1..8
        for i in range(8):
            x = 540 + (i - 3.5) * 62
            on = i <= idx
            r = 15 if i != idx else 20 + 3 * math.sin(t * 10)
            c.drawCircle(x, 205, r + 5, P(INK))
            c.drawCircle(x, 205, r, P(YELLOW if on else WHITE))
        # product slams in from the side with a squash
        k = prog(t, t0, 0.32)
        x = 540 + ndir * -900 * (1 - eo(k))
        sq = 1 + 0.12 * decay(t, t0 + 0.32, 9) * math.sin((t - t0 - 0.32) * 30)
        box = 820 if name not in ("aircond", "set-tilam") else 960
        y = 830 + wob(t, 0.6, 10)
        speed_lines(c, CX, 830, t, 0.35 * decay(t, t0 + 0.2, 4), seed=idx)
        draw_prod(c, name, x, y, box, rot=ndir * (-4 + 8 * (1 - eo(k))) + wob(t, 0.5, 1.5), sx=sq, sy=2 - sq)
        # name bubble
        sb = pop(t, tn, 0.3)
        bw = tw(label, 82) + 120
        bubble(c, 540, 380, max(560, bw), 170, tail=(ndir * 160, 150), scale=sb, rot=-2 * ndir)
        ct(c, label, 540, 380, 82, INK, ow=0, shadow=0, scale=sb, rot=-2 * ndir, maxw=860)
        # RM18 stamp
        rs = slam(t, trm, 0.17, 2.6)
        sx = 540 + ndir * 230
        burst(c, sx, 1185, 215, YELLOW, n=15, seed=60 + idx, scale=rs, rot=t * 20, grad=(WHITE, YELLOW))
        ct(c, "RM18", sx, 1165, 140, MAGENTA, scale=rs, rot=-9 * ndir, ow=16)
        ct(c, "/BULAN", sx, 1258, 48, INK, scale=rs, rot=-9 * ndir, ow=0, shadow=0)
        if t >= trm:
            sparkles(c, t, sx, 1185, 260, 200, n=5, seed=idx, colr=WHITE, size=30)
        ct(c, f"{idx + 1}/8", 975, 205, 44, WHITE, ow=8, scale=pop(t, t0, 0.3))
    return fn


GRID = ["penapis-air", "penapis-udara", "washer-dryer", "peti-ais", "outdoor-filter", "set-tilam",
        "massage-chair", "aircond"]
GRID_COLS = [("#18E0FF", "#0A9EE0"), ("#C8FF2E", "#86D600"), ("#FF5FDC", "#C81AAE"), ("#FFE94A", "#FFB800"),
             ("#A46BFF", "#6A1BFF"), ("#FF9A3C", "#FF5A1A"), ("#45F0D0", "#0FB59A"), ("#FF7AA8", "#F0306E")]


def comic_grid(c, t, t0, y0=240, y1=1400, a=1.0, box_k=0.78, stagger=0.09):
    rows, cols = 4, 2
    gap = 16
    cw = (W - 60 - gap) / cols
    ch = (y1 - y0 - gap * (rows - 1)) / rows
    for i, name in enumerate(GRID):
        r, cc = divmod(i, cols)
        x = 30 + cc * (cw + gap)
        y = y0 + r * (ch + gap)
        s = pop(t, t0 + i * stagger, 0.3)
        if s <= 0:
            continue
        c.save()
        c.translate(x + cw / 2, y + ch / 2)
        c.scale(s, s)
        c.rotate(-1.5 if (r + cc) % 2 else 1.5)
        rect = skia.Rect.MakeXYWH(-cw / 2, -ch / 2, cw, ch)
        c.save()
        c.clipRect(rect, skia.ClipOp.kIntersect, True)
        c.drawColor(col(GRID_COLS[i][1]))
        rays(c, 0, 0, 14, 600, t * 20 * (1 if i % 2 else -1), GRID_COLS[i][0], 1.0)
        c.restore()
        c.drawRect(rect, P(INK, stroke=9))
        c.restore()
        draw_prod(c, name, x + cw / 2, y + ch / 2 + wob(t, 0.7, 5, i), min(cw, ch) * box_k * 1.15, sc=s,
                  alpha=a, shadow=0.3)


def s_semua(c, t):  # 43.64 - 45.9  "Semua RM18!"
    c.drawColor(col(INK))
    comic_grid(c, t, 43.64)
    dim = eo(prog(t, 44.4, 0.15))
    c.drawRect(skia.Rect.MakeWH(W, H), P(INK, 0.35 * dim))
    speed_lines(c, CX, 820, t, 0.5 * decay(t, 44.46, 1.3), seed=12)
    bs = slam(t, 44.46, 0.18, 3.0)
    burst(c, 540, 820, 380, MAGENTA, n=18, seed=71, scale=bs * (1 + 0.03 * math.sin(t * 9)), rot=t * 12,
          grad=("#FF7BE6", "#E0109F"), ow=12)
    ct(c, "SEMUA", 540, 650, 100, YELLOW, scale=bs, rot=-6)
    ct(c, "RM18!", 540, 820, 230, WHITE, scale=bs, rot=-6, ow=26, grad=(WHITE, "#FFF27A"))
    confetti(c, t, 44.46, n=90, seed=7, y0=820)


def s_bayang(c, t):  # 45.9 - 56.7  "Bayangkan..."
    # background: dreamy sky that turns night for "tidur lena", sunrise for "bangun", cool for "sejuk"
    night = eo(prog(t, 50.45, 0.5)) * (1 - eo(prog(t, 53.0, 0.6)))
    morn = eo(prog(t, 53.0, 0.6)) * (1 - eo(prog(t, 54.65, 0.5)))
    cool = eo(prog(t, 54.65, 0.5))
    top = mix(mix(mix("#7FD8FF", "#0B0F3A", night), "#FFB347", morn), "#7FF0FF", cool)
    bot = mix(mix(mix("#D6A8FF", "#2A1B6B", night), "#FF6FA0", morn), "#4FA8FF", cool)
    grad_bg(c, top, bot)
    if morn > 0:
        sy = 1250 - 420 * eo(prog(t, 53.0, 1.2))
        rays(c, 540, sy, 18, 1600, t * 10, "#FFF3B0", 0.45 * morn)
        soft_circle(c, 540, sy, 420, "#FFF3B0", 0.8 * morn)
        c.drawCircle(540, sy, 170, P("#FFE14A", morn))
        c.drawCircle(540, sy, 170, P(INK, morn, stroke=9))
    if night > 0:
        moon(c, 840, 520, 90, night)
        rng = np.random.default_rng(6)
        for i in range(22):
            star(c, rng.uniform(40, 1040), rng.uniform(170, 1300), rng.uniform(8, 18),
                 night * (0.4 + 0.6 * abs(math.sin(t * 2 + i))))
    dots(c, WHITE, 0.12)
    # drifting clouds
    if night < 0.99:
        c.saveLayerAlpha(None, int(140 * (1 - night)))
        for i in range(4):
            x = ((i * 330 + t * 40) % 1500) - 200
            cloud(c, x, 560 + i * 230 + (i % 2) * 60, 90 + 20 * (i % 2), WHITE, 1.0, ow=0)
        c.restore()
    # header thought bubble
    hs = pop(t, 45.98, 0.4)
    if hs > 0:
        c.save()
        c.translate(540, 300)
        c.scale(hs, hs)
        c.scale(1.25, 1.0)
        cloud(c, 0, 0, 330, WHITE, 1.0, ow=9)
        c.restore()
        ct(c, "BAYANGKAN...", 540, 300, 92, PURPLE, ow=0, shadow=0, scale=hs, rot=-3, maxw=600)
        for k, (dx, dy, r) in enumerate([(-300, 150, 26), (-350, 210, 16)]):
            c.drawCircle(540 + dx, 300 + dy, (r + 6) * hs, P(INK))
            c.drawCircle(540 + dx, 300 + dy, r * hs, P(WHITE))

    # sub-panels slide in from the right
    panels = [(46.9, 48.7), (48.7, 50.45), (50.45, 53.0), (53.0, 54.65), (54.65, 56.75)]

    def off(i):
        a, b = panels[i]
        return 1100 * (1 - eo(prog(t, a - 0.05, 0.4))) - 1100 * eo(prog(t, b - 0.05, 0.4))

    if 46.8 <= t < 49.1:  # air bersih
        o = off(0)
        draw_prod(c, "penapis-air", 330 + o, 890, 620, rot=-3)
        # glass filling
        gx, gy = 810 + o, 1040
        lvl = eo(prog(t, 47.76, 0.9))
        gp = skia.Path().moveTo(gx - 120, gy - 190).lineTo(gx + 120, gy - 190).lineTo(gx + 95, gy + 170)
        gp.lineTo(gx - 95, gy + 170).close()
        c.save()
        c.clipPath(gp, skia.ClipOp.kIntersect, True)
        c.drawRect(skia.Rect.MakeXYWH(gx - 130, gy + 170 - 340 * lvl, 260, 400), P("#4FD2FF", 0.9))
        c.drawRect(skia.Rect.MakeXYWH(gx - 130, gy + 170 - 340 * lvl, 260, 14), P(WHITE, 0.8))
        c.restore()
        c.drawPath(gp, P(WHITE, 0.25))
        c.drawPath(gp, P(INK, stroke=9))
        if 47.7 < t < 48.7:
            for k in range(3):
                ph = ((t - 47.7) * 3 + k / 3) % 1.0
                drop(c, gx, gy - 400 + ph * 220, 20, "#4FD2FF", 1 - ph)
        sparkles(c, t, gx, gy - 40, 150, 200, n=5, seed=31, colr=WHITE, size=28)
        pill(c, 540 + o, 1290, "AIR BERSIH", 70, CYAN, INK, rot=-4, scale=pop(t, 48.18, 0.3))
    if 48.6 <= t < 50.85:  # udara segar
        o = off(1)
        draw_prod(c, "penapis-udara", 330 + o, 900, 640, rot=3)
        for k in range(5):  # wind swirls
            y = 640 + k * 110
            p = skia.Path().moveTo(470 + o, y)
            p.cubicTo(640 + o, y - 90, 800 + o, y + 90, 1000 + o, y - 20)
            f = ((t - 48.78) * 0.8 + k * 0.17) % 1.0
            seg = skia.Path()
            pm = skia.PathMeasure(p, False)
            L = pm.getLength()
            pm.getSegment(L * max(0, f - 0.45), L * f, seg, True)
            c.drawPath(seg, P(INK, 0.9, stroke=20))
            c.drawPath(seg, P(WHITE, 1, stroke=11))
        rng = np.random.default_rng(8)
        for k in range(6):  # leaves
            ph = ((t - 48.7) * 0.5 + rng.uniform()) % 1.0
            lx = 520 + o + ph * 520
            ly = 700 + rng.uniform(0, 500) + math.sin(ph * 9) * 40
            c.save()
            c.translate(lx, ly)
            c.rotate(ph * 400)
            c.drawOval(skia.Rect.MakeXYWH(-26, -12, 52, 24), P("#3FD16A"))
            c.drawOval(skia.Rect.MakeXYWH(-26, -12, 52, 24), P(INK, stroke=5))
            c.restore()
        pill(c, 540 + o, 1290, "UDARA SEGAR", 70, LIME, INK, rot=3, scale=pop(t, 50.04, 0.3))
    if 50.35 <= t < 53.4:  # tidur lena
        o = off(2)
        squish = 1 - 0.08 * decay(t, 52.56, 5) * math.sin((t - 52.56) * 22) if t > 52.56 else 1.0
        draw_prod(c, "set-tilam", 540 + o, 930, 880, sx=1 / squish, sy=squish)
        for k in range(3):  # Zzz
            ph = ((t - 50.5) * 0.55 + k / 3) % 1.0
            ct(c, "Z", 760 + o + ph * 160, 640 - ph * 260, 60 + 40 * ph, WHITE, alpha=math.sin(ph * math.pi),
               rot=-12, ow=9)
        pill(c, 380 + o, 1270, "TIDUR LENA", 66, "#8C6BFF", WHITE, rot=-4, scale=pop(t, 51.58, 0.3))
        pill(c, 760 + o, 1320, "TILAM EMPUK", 54, YELLOW, INK, rot=5, scale=pop(t, 52.56, 0.3))
    if 52.9 <= t < 55.05:  # bangun segar
        o = off(3)
        s = pop(t, 53.96, 0.4)
        ct(c, "BANGUN", 540 + o, 930, 150, WHITE, scale=s, rot=-5, grad=(WHITE, "#FFF1B8"))
        ct(c, "SEGAR!", 540 + o, 1090, 170, YELLOW, scale=pop(t, 54.24, 0.35), rot=-5, grad=(YELLOW, ORANGE))
        ct(c, "ESOK PAGI...", 540 + o, 760, 72, INK, ow=0, shadow=0, alpha=eo(prog(t, 53.04, 0.3)), rot=-3)
        sparkles(c, t, 540 + o, 980, 400, 220, n=8, seed=44, colr=WHITE, size=34)
    if 54.55 <= t < 56.8:  # sejuk & tenang
        o = off(4)
        ax, ay = 540 + o, 760
        draw_prod(c, "aircond", ax, ay, 880, rot=-3)
        for k in range(6):  # cool breeze
            ph = ((t - 54.7) * 0.9 + k / 6) % 1.0
            x = ax - 300 + k * 120
            p = skia.Path().moveTo(x, ay + 170)
            p.cubicTo(x - 40, ay + 300, x + 40, ay + 420, x - 10, ay + 560)
            seg = skia.Path()
            pm = skia.PathMeasure(p, False)
            L = pm.getLength()
            pm.getSegment(L * max(0, ph - 0.4), L * ph, seg, True)
            c.drawPath(seg, P("#DFF8FF", 0.95, stroke=12))
        rng = np.random.default_rng(12)
        for k in range(12):  # snowflakes
            ph = ((t - 54.6) * 0.4 + rng.uniform()) % 1.0
            sx = rng.uniform(80, 1000) + o
            syy = 850 + ph * 600
            r = rng.uniform(14, 26)
            for j in range(3):
                ang = math.radians(j * 60 + t * 60)
                c.drawLine(sx - math.cos(ang) * r, syy - math.sin(ang) * r, sx + math.cos(ang) * r,
                           syy + math.sin(ang) * r, P(WHITE, 1 - ph, stroke=5))
        pill(c, 540 + o, 1330, "SEJUK & TENANG", 70, "#9BEFFF", INK, rot=-3, scale=pop(t, 55.46, 0.3))


def battery(c, x, y, s, lvl, colr, a=1.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rrect(c, -110 + 8, -60 + 10, 220, 120, 20, P(INK, a))
    rrect(c, -110, -60, 220, 120, 20, P(WHITE, a))
    rrect(c, 110, -24, 22, 48, 6, P(INK, a))
    rrect(c, -96, -46, 192 * lvl, 92, 12, P(colr, a))
    rrect(c, -110, -60, 220, 120, 20, P(INK, a, stroke=10))
    c.restore()


def s_spa(c, t):  # 56.7 - 64.14  "Penat kerja seharian? Duduk atas massage chair, tutup mata, spa kat rumah"
    calm = eo(prog(t, 58.16, 0.5))
    pop_bg(c, t, mix("#5A5A7A", "#38E0C8", calm), mix("#33334A", "#1B6E8F", calm), spin=3 + 2 * calm, dot_a=0.2)
    # PENAT? + low battery
    pa = 1 - calm
    if pa > 0:
        s = pop(t, 56.78, 0.35)
        ct(c, "PENAT KERJA", 540, 470, 92, WHITE, scale=s, rot=-4, alpha=pa)
        ct(c, "SEHARIAN?", 540, 590, 120, YELLOW, scale=pop(t, 57.4, 0.3), rot=-4, alpha=pa)
        blink = 1 if int(t * 4) % 2 == 0 else 0.35
        battery(c, 540, 860, 1.6 * s, 0.12, RED, pa * blink)
        face(c, 540, 1130, 120 * s, "sad", t, pa)
    if calm > 0:
        cx, cy = 540, 930
        # massage pulses
        if t > 58.9:
            for k in range(4):
                ph = ((t - 58.98) * 0.7 + k / 4) % 1.0
                r = 300 + ph * 420
                c.drawCircle(cx, cy, r, P(WHITE, 0.45 * (1 - ph), stroke=10))
        x = 540 + 900 * (1 - eo(prog(t, 58.16, 0.45)))
        vib = math.sin(t * 50) * 2.5 if t > 58.98 else 0
        draw_prod(c, "massage-chair", x + vib, cy, 860, rot=-2)
        lvl = 0.12 + 0.88 * eio(prog(t, 58.4, 5.0))
        bc = mix(mix(RED, YELLOW, clamp(lvl * 2)), GREEN, clamp(lvl * 2 - 1))
        battery(c, 870, 300, 0.75 * calm, lvl, bc, calm)
        ct(c, "TENAGA", 870, 210, 40, WHITE, alpha=calm, ow=7)
        ct(c, "DUDUK & RELAKS", 400, 330, 70, WHITE, scale=pop(t, 58.2, 0.3), rot=-4)
        # tutup mata: calm face + vignette
        ea = eo(prog(t, 59.7, 0.4))
        if ea > 0:
            vignette(c, 0.45 * ea * (1 - eo(prog(t, 60.8, 0.6))))
            face(c, 200, 560, 95 * pop(t, 59.7, 0.35), "calm", t)
            ct(c, "ahh~", 330, 440, 64, WHITE, alpha=ea, rot=-10, ow=8, fnt="xb")
        sa = eo(prog(t, 60.8, 0.4))
        if sa > 0:
            rng = np.random.default_rng(14)
            for k in range(16):  # bubbles
                ph = ((t - 60.8) * 0.35 + rng.uniform()) % 1.0
                bx = rng.uniform(60, 1020) + math.sin(ph * 8 + k) * 20
                by = 1450 - ph * 1200
                r = rng.uniform(12, 34)
                c.drawCircle(bx, by, r, P(WHITE, 0.25 * sa))
                c.drawCircle(bx, by, r, P(WHITE, 0.8 * sa * (1 - ph), stroke=4))
            sparkles(c, t, 540, 900, 420, 420, n=8, seed=18, colr="#FFF6C8", size=30)
            ss = slam(t, 62.66, 0.17, 2.2)
            burst(c, 540, 1235, 190, MAGENTA, n=14, seed=81, scale=ss, rot=t * 10, grad=("#FF8BEA", "#E0109F"))
            ct(c, "SPA", 540, 1215, 130, WHITE, scale=ss, rot=-6, ow=15)
            ct(c, "KAT RUMAH!", 540, 1300, 46, YELLOW, scale=ss, rot=-6, ow=8)


def gear(c, x, y, r, colr):
    p = skia.Path()
    for i in range(16):
        ang = i * math.pi / 8
        rr = r if i % 2 == 0 else r * 0.78
        a0, a1 = ang - math.pi / 16, ang + math.pi / 16
        if i == 0:
            p.moveTo(x + math.cos(a0) * rr, y + math.sin(a0) * rr)
        else:
            p.lineTo(x + math.cos(a0) * rr, y + math.sin(a0) * rr)
        p.lineTo(x + math.cos(a1) * rr, y + math.sin(a1) * rr)
    p.close()
    hole = skia.Path()
    hole.addCircle(x, y, r * 0.35)
    p = skia.Op(p, hole, skia.PathOp.kDifference_PathOp)
    c.drawPath(p, P(colr))
    c.drawPath(p, P(INK, stroke=5))


def wrench(c, x, y, r, colr, bg):
    c.drawLine(x - r * 0.6, y + r * 0.6, x + r * 0.2, y - r * 0.2, P(INK, stroke=r * 0.5))
    c.drawLine(x - r * 0.6, y + r * 0.6, x + r * 0.2, y - r * 0.2, P(colr, stroke=r * 0.32))
    c.drawCircle(x + r * 0.35, y - r * 0.35, r * 0.5, P(colr))
    c.drawCircle(x + r * 0.35, y - r * 0.35, r * 0.5, P(INK, stroke=5))
    c.save()
    c.translate(x + r * 0.55, y - r * 0.55)
    c.rotate(45)
    c.drawRect(skia.Rect.MakeXYWH(-r * 0.14, -r * 0.4, r * 0.28, r * 0.5), P(bg))
    c.restore()


def shield(c, x, y, r, colr):
    p = skia.Path().moveTo(x, y - r).lineTo(x + r * 0.85, y - r * 0.65).lineTo(x + r * 0.78, y + r * 0.1)
    p.quadTo(x + r * 0.6, y + r * 0.75, x, y + r).quadTo(x - r * 0.6, y + r * 0.75, x - r * 0.78, y + r * 0.1)
    p.lineTo(x - r * 0.85, y - r * 0.65).close()
    c.drawPath(p, P(colr))
    c.drawPath(p, P(INK, stroke=6))
    c.drawPath(check_path(x, y, r * 0.7), P(WHITE, stroke=r * 0.2))


def s_percuma(c, t):  # 64.14 - 70.28  "Dan paling best, pemasangan/servis/waranti percuma. Tak ada kos tersembunyi"
    pop_bg(c, t, "#C8FF2E", "#14B86A", spin=10, dot_a=0.2)
    bs = slam(t, 64.54, 0.17, 2.2)
    burst(c, 540, 330, 250, YELLOW, n=16, seed=91, scale=bs, rot=t * 8, grad=(WHITE, YELLOW))
    ct(c, "PALING", 540, 285, 84, MAGENTA, scale=bs, rot=-5, ow=11)
    ct(c, "BEST!", 540, 380, 104, MAGENTA, scale=bs, rot=-5, ow=13)
    rows = [("PEMASANGAN", 65.38, 65.96, "wrench"), ("SERVIS", 66.54, 67.08, "gear"),
            ("WARANTI", 67.56, 68.16, "shield")]
    for i, (lab, t_in, t_free, icon) in enumerate(rows):
        k = prog(t, t_in - 0.05, 0.3)
        if k <= 0:
            continue
        y = 640 + i * 205
        x = 540 + (1 - eo(k)) * (1100 if i % 2 == 0 else -1100)
        c.save()
        c.translate(x, y)
        c.rotate(-2 if i % 2 == 0 else 2)
        rrect(c, -460 + 10, -82 + 13, 920, 164, 26, P(INK))
        rrect(c, -460, -82, 920, 164, 26, P(WHITE))
        rrect(c, -460, -82, 920, 164, 26, P(INK, stroke=9))
        c.drawCircle(-360, 0, 62, P(CYAN))
        c.drawCircle(-360, 0, 62, P(INK, stroke=7))
        if icon == "wrench":
            wrench(c, -360, 0, 46, "#FFD23F", CYAN)
        elif icon == "gear":
            gear(c, -360, 0, 44, "#FFD23F")
        else:
            shield(c, -360, 0, 46, "#FFD23F")
        c.restore()
        ct(c, lab, x - 95, y, 66, INK, ow=0, shadow=0, rot=-2 if i % 2 == 0 else 2, maxw=330)
        ss = slam(t, t_free, 0.15, 2.4)
        if ss > 0:
            c.save()
            c.translate(x + 285, y + 5)
            c.rotate(-10)
            c.scale(ss, ss)
            rrect(c, -165 + 7, -52 + 9, 330, 104, 14, P(INK))
            rrect(c, -165, -52, 330, 104, 14, P(MAGENTA))
            rrect(c, -165, -52, 330, 104, 14, P(INK, stroke=7))
            c.restore()
            ct(c, "PERCUMA!", x + 285, y + 5, 62, WHITE, scale=ss, rot=-10, ow=9, shadow=0, maxw=300)
    # no hidden costs
    hs = slam(t, 69.24, 0.17, 2.2)
    if hs > 0:
        c.save()
        c.translate(540, 1295)
        c.rotate(-3)
        c.scale(hs, hs)
        rrect(c, -480 + 10, -75 + 13, 960, 150, 20, P(INK))
        rrect(c, -480, -75, 960, 150, 20, P(YELLOW))
        rrect(c, -480, -75, 960, 150, 20, P(INK, stroke=9))
        c.restore()
        ct(c, "TAK ADA KOS TERSEMBUNYI!", 540, 1295, 64, INK, ow=0, shadow=0, scale=hs, rot=-3, maxw=880)
    if t > 68.8:
        sparkles(c, t, 540, 900, 450, 500, n=8, seed=23, colr=WHITE, size=30)


def hazard(c, y, t, h=90, speed=200, rot=-4):
    c.save()
    c.translate(CX, y)
    c.rotate(rot)
    rect = skia.Rect.MakeXYWH(-700, -h / 2, 1400, h)
    c.save()
    c.clipRect(rect, skia.ClipOp.kIntersect, True)
    c.drawRect(rect, P(YELLOW))
    off = (t * speed) % 120
    for i in range(-14, 14):
        x = i * 120 + off
        p = skia.Path().moveTo(x, -h / 2).lineTo(x + 60, -h / 2).lineTo(x + 60 - h, h / 2).lineTo(x - h, h / 2).close()
        c.drawPath(p, P(INK))
    c.restore()
    c.drawRect(rect, P(INK, stroke=8))
    c.restore()


def s_stok(c, t):  # 70.28 - 73.68  "Tapi ingat, stok terhad. Siapa cepat, dia dapat."
    pop_bg(c, t, "#FF4D6A", "#B0002A", spin=18, dot_a=0.25)
    siren = 0.5 + 0.5 * math.sin(t * 14)
    soft_circle(c, 100, 330, 520, "#FF0030", 0.5 * siren)
    soft_circle(c, 980, 330, 520, "#FFD000", 0.5 * (1 - siren))
    hazard(c, 175, t, rot=-3)
    hazard(c, 1395, t, speed=-200, rot=3)
    ct(c, "TAPI INGAT!", 540, 370, 96, WHITE, scale=pop(t, 70.36, 0.3), rot=-4, alpha=1 - prog(t, 71.12, 0.1))
    bs = slam(t, 71.22, 0.17, 2.8)
    burst(c, 540, 620, 300, YELLOW, n=16, seed=101, scale=bs, rot=t * 12, grad=(WHITE, YELLOW))
    ct(c, "STOK", 540, 560, 120, RED, scale=bs, rot=-6, ow=14)
    ct(c, "TERHAD!", 540, 690, 130, RED, scale=bs, rot=-6, ow=15)
    # stock bar draining
    a = eo(prog(t, 71.3, 0.25))
    if a > 0:
        lvl = 1 - 0.9 * eio(prog(t, 71.4, 1.4))
        blink = 1 if lvl > 0.2 or int(t * 6) % 2 == 0 else 0.4
        x0, y0, bw = 140, 900, 800
        rrect(c, x0 + 8, y0 + 10, bw, 90, 45, P(INK, a))
        rrect(c, x0, y0, bw, 90, 45, P(WHITE, a))
        rrect(c, x0 + 10, y0 + 10, (bw - 20) * lvl, 70, 35, P(mix(GREEN, RED, 1 - lvl), a * blink))
        rrect(c, x0, y0, bw, 90, 45, P(INK, a, stroke=8))
        ct(c, f"TINGGAL {int(round(lvl * 100))}%", 540, y0 + 45, 46, INK, ow=0, shadow=0, alpha=a, skew=0)
    speed_lines(c, CX, 1150, t, 0.35 * (t > 72.1), seed=17)
    ct(c, "SIAPA CEPAT,", 540, 1110, 96, WHITE, scale=slam(t, 72.1, 0.15, 2.0), rot=-4)
    ct(c, "DIA DAPAT!", 540, 1240, 118, YELLOW, scale=slam(t, 72.98, 0.15, 2.0), rot=-4)


def s_jom(c, t):  # 73.68 - 76.7  "Jangan tunggu lagi. Jom Trade-In, Jom Coway."
    pop_bg(c, t, "#FFE94A", "#FF2BD6", spin=16, dot_a=0.22)
    # products marching along the top
    for i, name in enumerate(GRID):
        x = ((i * 190 + (t - 73.68) * 260) % 1520) - 220
        draw_prod(c, name, x, 260 + wob(t, 1.2, 10, i), 165, shadow=0.25)
    speed_lines(c, CX, 850, t, 0.4 * max(decay(t, 74.88, 1.5), decay(t, 75.78, 1.5)), seed=21)
    words = [("JANGAN", 73.76), ("TUNGGU", 74.22), ("LAGI!", 74.52)]
    size = 76
    gap = 24
    ws = [tw(w, size) for w, _ in words]
    x = 540 - (sum(ws) + gap * 2) / 2
    for (w, tt), wd in zip(words, ws):
        ct(c, w, x + wd / 2, 445, size, WHITE if w != "LAGI!" else YELLOW, scale=slam(t, tt, 0.13, 2.0), rot=-4)
        x += wd + gap
    bs = slam(t, 74.88, 0.16, 2.6)
    burst(c, 540, 820, 310, CYAN, n=18, seed=111, scale=bs, rot=t * 10, grad=(WHITE, CYAN))
    ct(c, "JOM", 540, 735, 100, MAGENTA, scale=bs, rot=-6, ow=13)
    ct(c, "TRADE-IN!", 540, 855, 150, WHITE, scale=bs, rot=-6, ow=19, grad=(WHITE, "#FFF6B0"))
    for side in (-1, 1):
        bolt(c, 540 + side * 470, 960, 90 * pop(t, 75.0, 0.3), side * 15 + wob(t, 3, 4), YELLOW)
    cs = slam(t, 75.78, 0.16, 2.6)
    c.save()
    c.translate(540, 1185)
    c.rotate(-4)
    c.scale(cs, cs)
    rrect(c, -400 + 10, -105 + 13, 800, 210, 105, P(INK))
    rrect(c, -400, -105, 800, 210, 105, P(PURPLE))
    rrect(c, -400, -105, 800, 210, 105, P(INK, stroke=10))
    c.restore()
    ct(c, "JOM COWAY!", 540, 1185, 118, WHITE, scale=cs, rot=-4, ow=0, shadow=0, maxw=720)
    confetti(c, t, 75.78, n=90, seed=12, y0=1150)


def chat_icon(c, x, y, r, a=1.0):
    p = skia.Path()
    p.addCircle(x, y, r)
    tail = skia.Path().moveTo(x - r * 0.75, y + r * 0.35).lineTo(x - r * 1.05, y + r * 1.05).lineTo(
        x - r * 0.15, y + r * 0.85).close()
    p = skia.Op(p, tail, skia.PathOp.kUnion_PathOp)
    c.drawPath(p, P(GREEN, a))
    c.drawPath(p, P(INK, a, stroke=7))
    for k in (-1, 0, 1):
        c.drawCircle(x + k * r * 0.4, y, r * 0.13, P(WHITE, a))


def s_cta(c, t):  # 76.7 - end  "DM saya 011-5110 9343 saya Eppy Coway"
    pop_bg(c, t, "#FF4FD8", "#6A1BFF", spin=8, dot_a=0.22, dot_col="#1B0A3C")
    # header
    hs = slam(t, 76.78, 0.16, 2.2)
    burst(c, 540, 300, 270, YELLOW, n=18, seed=121, scale=hs * (1 + 0.02 * math.sin(t * 6)), rot=t * 6,
          grad=(WHITE, YELLOW), jag=0.15)
    ct(c, "DM SAYA", 540, 290, 116, MAGENTA, scale=hs, rot=-5, ow=15)
    pill(c, 540, 430, "SEKARANG!", 60, INK, YELLOW, rot=-4, scale=pop(t, 77.0, 0.3))
    # product row (2 x 4) bobbing
    for i, name in enumerate(GRID):
        r, cc = divmod(i, 4)
        x = 150 + cc * 260
        y = 650 + r * 250 + wob(t, 0.8, 8, i * 0.8)
        s = pop(t, 76.9 + i * 0.09, 0.35)
        draw_prod(c, name, x, y, 225, sc=s, rot=wob(t, 0.5, 3, i), shadow=0.3)
    # RM18 badge
    bs = pop(t, 77.3, 0.4)
    burst(c, 140, 300, 112, LIME, n=13, seed=131, scale=bs, rot=-t * 15)
    ct(c, "RM18", 140, 285, 58, MAGENTA, scale=bs, rot=-12, ow=9)
    ct(c, "/BULAN", 140, 333, 28, INK, scale=bs, rot=-12, ow=0, shadow=0)
    # phone number pill, digits arrive as they are spoken
    pa = pop(t, 77.5, 0.35)
    if pa > 0:
        pulse = 1 + 0.03 * math.sin(t * 7) * (t > 81.6)
        c.save()
        c.translate(540, 1115)
        c.rotate(-2)
        c.scale(pa * pulse, pa * pulse)
        rrect(c, -480 + 10, -100 + 13, 960, 200, 100, P(INK))
        rrect(c, -480, -100, 960, 200, 100, P(WHITE))
        rrect(c, -480, -100, 960, 200, 100, P(INK, stroke=10))
        c.restore()
        chat_icon(c, 540 - 380 * pa * pulse, 1110, 62 * pa * pulse)
        parts = [("011-", 77.6), ("5110 ", 78.68), ("9343", 79.68)]
        size = 104
        full = "".join(p[0] for p in parts)
        f = font("black", size)
        x = 540 + 75 - f.measureText(full) / 2
        for s_, tt in parts:
            wd = f.measureText(s_)
            sc = pop(t, tt, 0.3)
            ct(c, s_.strip(), x + f.measureText(s_.strip()) / 2, 1112, size, PURPLE, scale=sc * pa, rot=-2, ow=0,
               shadow=0, skew=-0.06)
            x += wd
    # name tag
    ns = slam(t, 82.26, 0.17, 2.0)
    if ns > 0:
        c.save()
        c.translate(540, 1318)
        c.rotate(3)
        c.scale(ns, ns)
        rrect(c, -330 + 10, -66 + 13, 660, 132, 22, P(INK))
        rrect(c, -330, -66, 660, 132, 22, P(YELLOW))
        rrect(c, -330, -66, 660, 132, 22, P(INK, stroke=9))
        c.restore()
        ct(c, "EPPY COWAY", 540, 1318, 82, INK, scale=ns, rot=3, ow=0, shadow=0)
        sparkles(c, t, 540, 1300, 360, 90, n=6, seed=41, colr=WHITE, size=30)
    ta = eo(prog(t, 78.0, 0.5))
    ct(c, "Pemasangan • Servis • Waranti PERCUMA", 540, 1430, 40, WHITE, fnt="xb", alpha=ta, ow=7, shadow=0.6,
       skew=0)
    ct(c, "*Tertakluk kepada terma & syarat", 540, 1490, 28, WHITE, fnt="bold", alpha=0.85 * ta, ow=5, shadow=0,
       skew=0)
    if t > 82.3:
        confetti(c, t, 82.3, n=70, seed=19, y0=1300, spread=0.8)


SCENE_FNS = ([s_air, s_peti, s_aircond, s_mahal, s_tunggu, s_tradein, s_harga]
             + [parade_scene(i) for i in range(8)] + [s_semua, s_bayang, s_spa, s_percuma, s_stok, s_jom, s_cta])
assert len(SCENE_FNS) == len(SCENE_T)
WIPES = ["slash", "iris", "burst", "slashR", "bars"]
WIPE_D = 0.26


def wipe_clip(kind, p):
    path = skia.Path()
    if kind in ("slash", "slashR"):
        xl = -500 + p * (W + 1000)
        if kind == "slash":
            path.moveTo(-600, 0).lineTo(xl + 280, 0).lineTo(xl - 280, H).lineTo(-600, H).close()
            edge = ((xl + 280, 0), (xl - 280, H))
        else:
            xr = W - xl + 0
            path.moveTo(W + 600, 0).lineTo(xr - 280, 0).lineTo(xr + 280, H).lineTo(W + 600, H).close()
            edge = ((xr - 280, 0), (xr + 280, H))
        return path, ("line", edge)
    if kind == "iris":
        r = p * 1250
        path.addCircle(CX, 860, r)
        return path, ("circle", r)
    if kind == "burst":
        path = burst_path(CX, 860, p * 1500, n=12, seed=5, inner=0.72)
        return path, ("path", path)
    # bars
    n = 6
    bh = H / n
    for i in range(n):
        k = clamp(p * 1.6 - i * 0.12)
        k = eo(k)
        if i % 2 == 0:
            path.addRect(skia.Rect.MakeXYWH(0, i * bh, W * k, bh + 1))
        else:
            path.addRect(skia.Rect.MakeXYWH(W * (1 - k), i * bh, W * k, bh + 1))
    return path, None


def draw_scene(c, i, t):
    dx, dy, z = shake(t)
    c.save()
    c.translate(CX + dx, H * 0.45 + dy)
    c.scale(z, z)
    c.translate(-CX, -H * 0.45)
    SCENE_FNS[i](c, t)
    c.restore()


def draw_frame(c, frame):
    t = frame / FPS
    k = max(i for i, t0 in enumerate(SCENE_T) if t >= t0)
    lt = t - SCENE_T[k]
    if k > 0 and lt < WIPE_D:
        draw_scene(c, k - 1, t)
        p = eio(lt / WIPE_D)
        kind = WIPES[k % len(WIPES)]
        path, edge = wipe_clip(kind, p)
        c.save()
        c.clipPath(path, skia.ClipOp.kIntersect, True)
        draw_scene(c, k, t)
        c.restore()
        if edge:
            if edge[0] == "line":
                (x0, y0), (x1, y1) = edge[1]
                c.drawLine(x0, y0, x1, y1, P(INK, stroke=40))
                c.drawLine(x0, y0, x1, y1, P(LIME, stroke=18))
            elif edge[0] == "circle":
                c.drawCircle(CX, 860, edge[1], P(INK, stroke=40))
                c.drawCircle(CX, 860, edge[1], P(YELLOW, stroke=18))
            else:
                c.drawPath(edge[1], P(INK, stroke=36))
                c.drawPath(edge[1], P(WHITE, stroke=14))
    else:
        draw_scene(c, k, t)
    draw_captions(c, t)
    fa = flash(t)
    if fa > 0.004:
        c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, fa))
    if t > DUR - 0.5:
        c.drawRect(skia.Rect.MakeWH(W, H), P("#000000", prog(t, DUR - 0.5, 0.5)))


# ================================================================== output
def render_range(args):
    start, end, path = args
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    ff = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in range(start, end):
        c.clear(skia.ColorBLACK)
        draw_frame(c, f)
        surf.flushAndSubmit()
        ff.stdin.write(buf.tobytes())
    ff.stdin.close()
    ff.wait()
    return path


def frame_image(t):
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    c.clear(skia.ColorBLACK)
    draw_frame(c, int(round(t * FPS)))
    surf.flushAndSubmit()
    return Image.fromarray(buf[..., :3].copy())


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        frame_image(float(sys.argv[2])).save(sys.argv[3])
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--sheet":
        out, ts = sys.argv[2], [float(x) for x in sys.argv[3:]]
        cols = min(6, len(ts))
        rows = math.ceil(len(ts) / cols)
        tw_, th_ = 270, 480
        sheet = Image.new("RGB", (cols * tw_, rows * (th_ + 30)), (20, 20, 20))
        from PIL import ImageDraw
        d = ImageDraw.Draw(sheet)
        for i, tt in enumerate(ts):
            im = frame_image(tt).resize((tw_, th_), Image.LANCZOS)
            x, y = (i % cols) * tw_, (i // cols) * (th_ + 30)
            sheet.paste(im, (x, y))
            d.text((x + 8, y + th_ + 6), f"{tt:.2f}s", fill=(255, 255, 255))
        sheet.save(out)
        return
    out_dir = os.path.join(ROOT, "output")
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
