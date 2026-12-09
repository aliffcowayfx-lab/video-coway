#!/usr/bin/env python3
"""Render the Coway product-range promo video (1080x1920, 30 fps), frame by frame,
synced to the voiceover's word timings. The look follows the sample video in the
Drive folder: cream paper, halftone dots, neon brush strokes, paint splats,
comic starbursts, RGB-split "sticker" cut-outs and a hand-drawn 12 fps boil.

    python3 video/render.py                      # full render -> output/_video_only.mp4
    python3 video/render.py --still 21.5 a.png   # one frame, for checking
"""
import json
import math
import os
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
import skia
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FONTS = os.path.join(os.path.dirname(REPO), "video", "fonts")
W, H, FPS = 1080, 1920, 30
DUR = 60.0
NFRAMES = int(round(DUR * FPS))
CX, CY = W / 2, 820

HANDLE = "@eppycoway"   # handle spoken in the voiceover; change here if it is spelt differently

# ------------------------------------------------------------------ colours
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def col(h, a=1.0):
    r, g, b = hx(h) if isinstance(h, str) else h
    return skia.ColorSetARGB(int(255 * max(0, min(1, a))), int(r), int(g), int(b))


PAPER, INK, WHITE = "#ECE3D2", "#1A1530", "#FFFFFF"
YEL, CYN, MAG, RED, BLU = "#FFE81A", "#25E2D2", "#E623C4", "#FF3B3B", "#2D5BFF"
ORG, GRN, GREY, NAVY = "#FF8A1F", "#38D26B", "#8E8A82", "#1C2560"

# ------------------------------------------------------------------ easing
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


def popin(t, t0, d=0.3):
    return eob(prog(t, t0, d)) if t >= t0 else 0.0


def decay(t, t0, k=8.0):
    return math.exp(-(t - t0) * k) if t >= t0 else 0.0


def boil(t, seed, amp=3.0, rot=1.2):
    """Hand-drawn jitter that changes 12 times a second."""
    r = np.random.default_rng((seed * 7919 + int(t * 12)) & 0xFFFFFFFF)
    v = r.uniform(-1, 1, 3)
    return v[0] * amp, v[1] * amp, v[2] * rot


# ------------------------------------------------------------------ fonts
TF = {k: skia.Typeface.MakeFromFile(os.path.join(FONTS, v)) for k, v in
      {"anton": "Anton-Regular.ttf", "black": "Poppins-Black.ttf", "xb": "Poppins-ExtraBold.ttf",
       "bold": "Poppins-Bold.ttf"}.items()}


@lru_cache(maxsize=256)
def font(name, size):
    f = skia.Font(TF[name], size)
    f.setEdging(skia.Font.Edging.kAntiAlias)
    return f


# ------------------------------------------------------------------ paint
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


def tint(colr, a=1.0):
    p = skia.Paint(AntiAlias=True)
    p.setColorFilter(skia.ColorFilters.Blend(col(colr), skia.BlendMode.kSrcIn))
    p.setAlphaf(clamp(a))
    return p


SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


def sk_img(arr):
    return skia.Image.fromarray(np.ascontiguousarray(arr), colorType=skia.kRGBA_8888_ColorType)


# ------------------------------------------------------------------ textures
_rng = np.random.default_rng(11)


def make_paper(seed):
    r = np.random.default_rng(seed)
    h, w = H // 2, W // 2
    low = ndimage.gaussian_filter(r.standard_normal((h, w)), 40)
    low /= np.abs(low).max() + 1e-9
    mid = ndimage.gaussian_filter(r.standard_normal((h, w)), 3)
    mid /= np.abs(mid).max() + 1e-9
    fine = r.standard_normal((h, w))
    base = np.array(hx(PAPER), np.float32)
    v = 9 * low + 5 * mid + 4 * fine
    rgb = np.clip(base[None, None, :] + v[..., None] * np.array([1, 0.97, 0.9]), 0, 255).astype(np.uint8)
    img = np.dstack([rgb, np.full((h, w), 255, np.uint8)])
    return sk_img(img)


PAPERS = [make_paper(s) for s in (1, 2)]


def make_halftone(kind, colr=INK, spacing=20, rmax=8.5):
    """Dot screen whose dot size follows a soft field (kind picks the field)."""
    surf = skia.Surface(W, H)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    r = np.random.default_rng(kind + 5)
    blob = ndimage.gaussian_filter(r.standard_normal((48, 27)), 4)
    blob = (blob - blob.min()) / (np.ptp(blob) + 1e-9)
    p = P(colr)
    for j, y in enumerate(range(0, H + spacing, spacing)):
        for x in range(-spacing, W + spacing, spacing):
            xx = x + (spacing / 2 if j % 2 else 0)
            u, v = xx / W, y / H
            if kind == 0:
                f = clamp(1.25 - math.hypot(u - 1.0, v - 0.05) * 1.6)
            elif kind == 1:
                f = clamp(1.2 - math.hypot(u - 0.0, v - 0.95) * 1.5)
            elif kind == 2:
                f = clamp(blob[min(47, int(v * 47)), min(26, int(u * 26))] * 1.8 - 0.75)
            else:
                f = clamp(1.0 - abs((u + v * 0.55) - 0.75) * 2.4)
            rr = rmax * f
            if rr > 0.8:
                c.drawCircle(xx, y, rr, p)
    return surf.makeImageSnapshot()


HALFTONES = [make_halftone(k) for k in range(4)]

_dot = np.zeros((18, 18, 4), np.uint8)
_yy, _xx = np.mgrid[0:18, 0:18]
_m = ((_xx - 8.5) ** 2 + (_yy - 8.5) ** 2) <= 4.6 ** 2
_dot[_m] = (26, 21, 48, 255)
DOT_SHADER = sk_img(_dot).makeShader(skia.TileMode.kRepeat, skia.TileMode.kRepeat, SAMP)

GRAIN = []
for _ in range(4):
    n = _rng.integers(0, 256, (H // 3, W // 3), dtype=np.uint8)
    GRAIN.append(sk_img(np.stack([n, n, n, np.full_like(n, 255)], -1)))

# ------------------------------------------------------------------ product stickers
STK = os.path.join(HERE, "_stickers")
PROD = {}
for _n in ["penapis-air", "penapis-udara", "kerusi-urut", "peti-sejuk", "washer-dryer", "aircond", "set-tilam",
           "outdoor-filter", "penapis-udara-lama"]:
    PROD[_n] = (sk_img(np.asarray(Image.open(os.path.join(STK, f"{_n}.png")).convert("RGBA"))),
                sk_img(np.asarray(Image.open(os.path.join(STK, f"{_n}_sil.png")).convert("RGBA"))))
ALL = list(PROD)


def product(c, name, x, y, h, rot=0.0, a=1.0, rgb=0.0, sq=(1.0, 1.0), shadow=1.0, wmax=None):
    if a <= 0.003 or h <= 1:
        return
    img, sil = PROD[name]
    s = h / img.height()
    if wmax and img.width() * s > wmax:
        s = wmax / img.width()
    w0, h0 = img.width(), img.height()
    c.save()
    c.translate(x, y)
    if rot:
        c.rotate(rot)
    c.scale(s * sq[0], s * sq[1])
    c.translate(-w0 / 2, -h0 / 2)
    if shadow:
        c.drawImage(sil, 16 / s, 20 / s, SAMP, tint(INK, 0.9 * a * shadow))
    if rgb > 0.5:
        c.drawImage(sil, -rgb / s, -rgb * 0.3 / s, SAMP, tint(MAG, a))
        c.drawImage(sil, rgb / s, rgb * 0.3 / s, SAMP, tint(CYN, a))
    c.drawImage(sil, 0, 0, SAMP, tint(WHITE, a))
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(a)
    c.drawImage(img, 0, 0, SAMP, p)
    c.restore()


# ------------------------------------------------------------------ voice loudness
def load_env():
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", os.path.join(REPO, "assets", "voiceover.mp3"),
         "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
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


# ------------------------------------------------------------------ text
def ctext(c, s, x, y, size, colr=INK, fnt="anton", rot=0.0, sc=1.0, a=1.0, rgb=0.0, stroke=0,
          stroke_col=WHITE, dots=False, shadow=True, align="c", skew=0.0):
    """Comic text: hard offset shadow, optional RGB split, white outline, halftone dots."""
    if a <= 0.004 or sc <= 0.003:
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
    if skew:
        c.skew(skew, 0)
    c.scale(sc, sc)
    if shadow:
        sh = size * 0.07
        if stroke:
            c.drawString(s, ox + sh, base + sh, f, P(INK, a, stroke=stroke))
        c.drawString(s, ox + sh, base + sh, f, P(INK, a))
    if stroke:
        c.drawString(s, ox, base, f, P(stroke_col, a, stroke=stroke))
    if rgb > 0.5:
        c.drawString(s, ox - rgb, base, f, P(MAG, a * 0.9))
        c.drawString(s, ox + rgb, base, f, P(CYN, a * 0.9))
    c.drawString(s, ox, base, f, P(colr, a))
    if dots:
        p = skia.Paint(AntiAlias=True)
        p.setShader(DOT_SHADER)
        p.setAlphaf(0.55 * a)
        c.drawString(s, ox, base, f, p)
    c.restore()
    return w * sc


def tw(s, size, fnt="anton"):
    return font(fnt, size).measureText(s)


def stamp(c, s, x, y, size, t, t0, colr=INK, rot=-6, seed=0, **kw):
    """Text that slams in on a word: big -> overshoot -> settle, RGB split decays, boils."""
    if t < t0:
        return
    k = prog(t, t0, 0.22)
    sc = 1.9 - 0.9 * eob(k, 1.6) if k < 1 else 1.0
    dx, dy, dr = boil(t, seed + 3, 2.5, 1.0)
    ctext(c, s, x + dx, y + dy, size, colr, rot=rot + dr, sc=sc, a=clamp(k * 4),
          rgb=14 * decay(t, t0, 5) + 3, **kw)


# ------------------------------------------------------------------ brush & paint
def smooth_path(pts):
    path = skia.Path()
    path.moveTo(*pts[0])
    if len(pts) == 2:
        path.lineTo(*pts[1])
        return path
    for i in range(1, len(pts) - 1):
        mx, my = (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2
        path.quadTo(pts[i][0], pts[i][1], mx, my)
    path.lineTo(*pts[-1])
    return path


def partial(path, f, f0=0.0):
    if f >= 1 and f0 <= 0:
        return path
    pm = skia.PathMeasure(path, False)
    L = pm.getLength()
    out = skia.Path()
    pm.getSegment(L * clamp(f0), L * clamp(f), out, True)
    return out


def brush(c, pts, w, colr, f=1.0, seed=0, a=1.0, f0=0.0, edge=INK):
    """Dry-brush stroke: rough main body + streaky bristles at the edges."""
    if f <= 0.002 or a <= 0.003:
        return
    path = partial(smooth_path(pts), f, f0)
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    L = math.hypot(x1 - x0, y1 - y0) + 1e-6
    nx, ny = -(y1 - y0) / L, (x1 - x0) / L
    p = P(colr, a, stroke=w * 0.82)
    p.setPathEffect(skia.DiscretePathEffect.Make(14, w * 0.045, seed))
    c.drawPath(path, p)
    r = np.random.default_rng(seed)
    for i in range(9):
        o = (i / 8 - 0.5) * w * 0.95
        bw = w * r.uniform(0.06, 0.16)
        q = P(colr, a * r.uniform(0.7, 1), stroke=bw, cap=False)
        q.setPathEffect(skia.DashPathEffect.Make([float(r.uniform(60, 260)), float(r.uniform(6, 50))],
                                                 float(r.uniform(0, 200))))
        c.save()
        c.translate(nx * o, ny * o)
        c.drawPath(path, q)
        c.restore()
    if edge:
        q = P(edge, a * 0.85, stroke=max(2.5, w * 0.035))
        q.setPathEffect(skia.DiscretePathEffect.Make(18, 2.0, seed + 1))
        c.save()
        c.translate(nx * w * 0.5, ny * w * 0.5)
        c.drawPath(path, q)
        c.restore()


@lru_cache(maxsize=64)
def splat_geom(seed):
    r = np.random.default_rng(seed + 100)
    n = 46
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
    rad = 1 + 0.16 * np.sin(ang * r.integers(3, 6) + r.uniform(0, 6)) + r.uniform(-0.08, 0.08, n)
    spikes = r.choice(n, 7, replace=False)
    rad[spikes] += r.uniform(0.25, 0.6, 7)
    drops = [(r.uniform(0, 2 * math.pi), r.uniform(1.15, 2.3), r.uniform(0.03, 0.13)) for _ in range(26)]
    streaks = [(r.uniform(0, 2 * math.pi), r.uniform(1.3, 2.1), r.uniform(0.03, 0.07)) for _ in range(6)]
    return ang, rad, drops, streaks


def splat(c, x, y, r, colr, f=1.0, seed=0, a=1.0):
    if f <= 0.002 or a <= 0.003:
        return
    ang, rad, drops, streaks = splat_geom(seed)
    k = eob(clamp(f), 1.4)
    p = P(colr, a)
    path = skia.Path()
    pts = [(x + math.cos(t) * r * rr * k, y + math.sin(t) * r * rr * k) for t, rr in zip(ang, rad)]
    path.moveTo(*pts[0])
    for i in range(len(pts)):
        p1, p2 = pts[i], pts[(i + 1) % len(pts)]
        path.quadTo(p1[0], p1[1], (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
    path.close()
    c.drawPath(path, p)
    kd = clamp(f * 1.6 - 0.2)
    for t, d, s in drops:
        if kd > 0:
            c.drawCircle(x + math.cos(t) * r * d * eo(kd), y + math.sin(t) * r * d * eo(kd), r * s * kd, p)
    for t, d, s in streaks:
        q = P(colr, a, stroke=r * s * 2)
        c.drawLine(x + math.cos(t) * r * 0.9 * k, y + math.sin(t) * r * 0.9 * k,
                   x + math.cos(t) * r * d * eo(kd), y + math.sin(t) * r * d * eo(kd), q)


def burst(c, x, y, r, colr=YEL, f=1.0, seed=0, outline=CYN, rot=0.0, n=13, a=1.0):
    """Comic starburst with an offset outline."""
    if f <= 0.002:
        return
    rr = np.random.default_rng(seed + 300)
    k = eob(clamp(f), 1.8)
    path = skia.Path()
    for i in range(n * 2):
        ang = math.radians(rot) + i * math.pi / n
        R = r * k * (1.0 if i % 2 == 0 else 0.6) * rr.uniform(0.82, 1.12)
        px, py = x + math.cos(ang) * R, y + math.sin(ang) * R
        path.moveTo(px, py) if i == 0 else path.lineTo(px, py)
    path.close()
    if outline:
        c.save()
        c.translate(14, 12)
        c.drawPath(path, P(outline, a, stroke=r * 0.07 + 6))
        c.restore()
    c.drawPath(path, P(colr, a))
    c.drawPath(path, P(INK, a * 0.9, stroke=4))


def speed_lines(c, x, y, r0, r1, n, colr=INK, a=0.25, seed=0, t=0.0):
    rr = np.random.default_rng(seed + int(t * 12))
    for i in range(n):
        ang = rr.uniform(0, 2 * math.pi)
        w = rr.uniform(4, 16)
        r_in = r0 * rr.uniform(0.9, 1.4)
        path = skia.Path()
        path.moveTo(x + math.cos(ang - 0.012) * r_in, y + math.sin(ang - 0.012) * r_in)
        path.lineTo(x + math.cos(ang) * r1, y + math.sin(ang) * r1)
        path.lineTo(x + math.cos(ang + 0.012) * r_in, y + math.sin(ang + 0.012) * r_in)
        path.close()
        c.drawPath(path, P(colr, a))
        del w


def motion_streaks(c, x, y, dirx, diry, n, length, colr, a, seed):
    r = np.random.default_rng(seed)
    for i in range(n):
        o = r.uniform(-200, 200)
        L = length * r.uniform(0.5, 1.0)
        px, py = x - diry * o, y + dirx * o
        c.drawLine(px, py, px - dirx * L, py - diry * L, P(colr, a * r.uniform(0.5, 1), stroke=r.uniform(4, 12)))


def sparkle(c, x, y, r, colr, a=1.0, rot=0.0):
    if a <= 0.003 or r <= 0:
        return
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    p = skia.Path()
    k = 0.22
    p.moveTo(0, -r)
    p.quadTo(r * k, -r * k, r, 0)
    p.quadTo(r * k, r * k, 0, r)
    p.quadTo(-r * k, r * k, -r, 0)
    p.quadTo(-r * k, -r * k, 0, -r)
    c.drawPath(p, P(INK, a, stroke=5))
    c.drawPath(p, P(colr, a))
    c.restore()


def heart_path(cx, cy, s):
    p = skia.Path()
    p.moveTo(cx, cy + s * 0.35)
    p.cubicTo(cx - s * 1.1, cy - s * 0.35, cx - s * 0.45, cy - s * 1.05, cx, cy - s * 0.45)
    p.cubicTo(cx + s * 0.45, cy - s * 1.05, cx + s * 1.1, cy - s * 0.35, cx, cy + s * 0.35)
    p.close()
    return p


def heart(c, x, y, s, colr=MAG, a=1.0):
    path = heart_path(x, y, s)
    c.save()
    c.translate(6, 7)
    c.drawPath(path, P(INK, a))
    c.restore()
    c.drawPath(path, P(colr, a))
    c.drawPath(path, P(INK, a, stroke=5))


def check(c, x, y, s, f, colr=GRN, a=1.0):
    path = skia.Path()
    path.moveTo(x - s * 0.5, y)
    path.lineTo(x - s * 0.12, y + s * 0.38)
    path.lineTo(x + s * 0.55, y - s * 0.45)
    pp = partial(path, f)
    c.drawPath(pp, P(INK, a, stroke=s * 0.32))
    c.drawPath(pp, P(colr, a, stroke=s * 0.2))


def panel(c, x, y, w, h, fill=WHITE, a=1.0, r=22, rot=0.0, border=7):
    c.save()
    c.translate(x, y)
    if rot:
        c.rotate(rot)
    rect = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2 + 12, -h / 2 + 14, w, h), r, r)
    c.drawRRect(rect, P(INK, a))
    rect = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), r, r)
    c.drawRRect(rect, P(fill, a))
    c.drawRRect(rect, P(INK, a, stroke=border))
    c.restore()


def label(c, s, x, y, t, t0, size=96, bar=YEL, txt=INK, seed=0, rot=-4):
    """Brush-stroke banner with text, wiping in from the left."""
    if t < t0:
        return
    w = tw(s, size) + 120
    f = eo(prog(t, t0, 0.22))
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    brush(c, [(-w / 2, 6), (0, -4), (w / 2, 4)], size * 1.15, bar, f=f, seed=seed)
    c.restore()
    k = prog(t, t0 + 0.06, 0.2)
    dx, dy, dr = boil(t, seed, 2, 0.8)
    ctext(c, s, x + dx, y + dy, size, txt, rot=rot + dr, sc=0.6 + 0.4 * eob(k), a=clamp(k * 3),
          rgb=8 * decay(t, t0, 6), shadow=False)


def drop_in(t, t0, d=0.32, frm=(0, -900)):
    """Offset + squash for something that slams in."""
    k = prog(t, t0, d)
    e = eo(k)
    ox, oy = frm[0] * (1 - e), frm[1] * (1 - e)
    land = decay(t, t0 + d * 0.8, 9)
    sq = (1 + 0.16 * land * math.sin((t - t0) * 30), 1 - 0.16 * land * math.sin((t - t0) * 30))
    return ox, oy, sq, k


# ------------------------------------------------------------------ objects
def battery(c, x, y, s, lvl, a=1.0):
    panel(c, x, y, s * 1.6, s * 0.8, WHITE, a, r=s * 0.12, border=10)
    c.drawRect(skia.Rect.MakeXYWH(x + s * 0.8, y - s * 0.17, s * 0.13, s * 0.34), P(INK, a))
    bars = int(math.ceil(lvl * 4))
    colr = GRN if lvl > 0.5 else (ORG if lvl > 0.25 else RED)
    for i in range(bars):
        c.drawRect(skia.Rect.MakeXYWH(x - s * 0.7 + i * s * 0.35, y - s * 0.28, s * 0.28, s * 0.56), P(colr, a))


def house_path(x, y, s):
    p = skia.Path()
    p.moveTo(x - s * 0.6, y - s * 0.1)
    p.lineTo(x, y - s * 0.65)
    p.lineTo(x + s * 0.6, y - s * 0.1)
    p.moveTo(x - s * 0.48, y - s * 0.2)
    p.lineTo(x - s * 0.48, y + s * 0.5)
    p.lineTo(x + s * 0.48, y + s * 0.5)
    p.lineTo(x + s * 0.48, y - s * 0.2)
    p.moveTo(x - s * 0.12, y + s * 0.5)
    p.lineTo(x - s * 0.12, y + s * 0.12)
    p.lineTo(x + s * 0.12, y + s * 0.12)
    p.lineTo(x + s * 0.12, y + s * 0.5)
    return p


def cloud(c, x, y, s, fill=WHITE, a=1.0, seed=0, outline=INK):
    blobs = [(-0.45, 0.08, 0.36), (-0.15, -0.18, 0.42), (0.25, -0.15, 0.4), (0.5, 0.1, 0.32), (0.05, 0.16, 0.42)]
    if outline:
        for bx, by, br in blobs:
            c.drawCircle(x + bx * s + 10, y + by * s + 12, br * s + 7, P(INK, a))
        for bx, by, br in blobs:
            c.drawCircle(x + bx * s, y + by * s, br * s + 7, P(outline, a))
    for bx, by, br in blobs:
        c.drawCircle(x + bx * s, y + by * s, br * s, P(fill, a))


def calendar(c, x, y, s, top, big, a=1.0, rot=0.0, header=RED):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    panel(c, 0, 0, s, s * 1.05, WHITE, a, r=s * 0.08)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-s / 2, -s * 0.525, s, s * 0.28), s * 0.08, s * 0.08),
                P(header, a))
    c.drawRect(skia.Rect.MakeXYWH(-s / 2, -s * 0.35, s, s * 0.1), P(header, a))
    c.drawLine(-s / 2, -s * 0.245, s / 2, -s * 0.245, P(INK, a, stroke=7))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-s / 2, -s * 0.525, s, s * 1.05), s * 0.08, s * 0.08),
                P(INK, a, stroke=7))
    for rx in (-0.25, 0.25):
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(rx * s - 10, -s * 0.6, 20, s * 0.16), 10, 10),
                    P(INK, a))
    ctext(c, top, 0, -s * 0.39, s * 0.15, WHITE, a=a, shadow=False)
    ctext(c, big, 0, s * 0.15, s * 0.36, INK, a=a, shadow=False, dots=True)
    c.restore()


def price_tag(c, x, y, s, txt, rot, a=1.0, fill=YEL):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    path = skia.Path()
    path.moveTo(-s * 0.9, -s * 0.38)
    path.lineTo(s * 0.62, -s * 0.38)
    path.lineTo(s * 0.95, 0)
    path.lineTo(s * 0.62, s * 0.38)
    path.lineTo(-s * 0.9, s * 0.38)
    path.close()
    c.save()
    c.translate(12, 14)
    c.drawPath(path, P(INK, a))
    c.restore()
    c.drawPath(path, P(fill, a))
    c.drawPath(path, P(INK, a, stroke=8))
    c.drawCircle(s * 0.66, 0, s * 0.07, P(INK, a))
    ctext(c, txt, -s * 0.12, 0, s * 0.42, INK, a=a, shadow=False)
    c.restore()


def clock(c, x, y, r, t, spin, a=1.0):
    c.drawCircle(x + 10, y + 12, r, P(INK, a))
    c.drawCircle(x, y, r, P(WHITE, a))
    c.drawCircle(x, y, r, P(INK, a, stroke=10))
    for i in range(12):
        ang = i * math.pi / 6
        c.drawLine(x + math.cos(ang) * r * 0.78, y + math.sin(ang) * r * 0.78, x + math.cos(ang) * r * 0.9,
                   y + math.sin(ang) * r * 0.9, P(INK, a, stroke=6))
    am = t * spin
    c.drawLine(x, y, x + math.sin(am) * r * 0.72, y - math.cos(am) * r * 0.72, P(RED, a, stroke=10))
    c.drawLine(x, y, x + math.sin(am / 12) * r * 0.48, y - math.cos(am / 12) * r * 0.48, P(INK, a, stroke=14))
    c.drawCircle(x, y, 12, P(INK, a))


def hazard(c, y, h, t, a=1.0, speed=300):
    c.save()
    c.clipRect(skia.Rect.MakeXYWH(-50, y, W + 100, h))
    c.drawRect(skia.Rect.MakeXYWH(-50, y, W + 100, h), P(YEL, a))
    off = (t * speed) % (h * 2)
    p = skia.Path()
    for i in range(-2, int(W / h) + 4):
        x0 = i * h * 2 + off - h
        p.moveTo(x0, y + h)
        p.lineTo(x0 + h, y)
        p.lineTo(x0 + h * 2, y)
        p.lineTo(x0 + h, y + h)
        p.close()
    c.drawPath(p, P(INK, a))
    c.restore()
    c.drawLine(-50, y, W + 50, y, P(INK, a, stroke=6))
    c.drawLine(-50, y + h, W + 50, y + h, P(INK, a, stroke=6))


def confetti(c, t, t0, n=60, seed=4):
    if t < t0:
        return
    r = np.random.default_rng(seed)
    u = t - t0
    cols = [YEL, CYN, MAG, RED, BLU, GRN]
    for i in range(n):
        x0 = CX + r.uniform(-120, 120)
        vx, vy = r.uniform(-900, 900), r.uniform(-1700, -700)
        x = x0 + vx * u
        y = CY + vy * u + 1500 * u * u
        if y > H + 50:
            continue
        c.save()
        c.translate(x, y)
        c.rotate(r.uniform(0, 360) + u * r.uniform(-500, 500))
        c.drawRect(skia.Rect.MakeXYWH(-13, -7, 26, 14), P(cols[i % len(cols)], 1 - prog(t, t0 + 1.4, 0.6)))
        c.restore()


# ------------------------------------------------------------------ scenes
def s_penat(c, t):  # 0 - 3.05  "korang pernah tak balik kerja penat gila,"
    brush(c, [(-80, 520), (500, 470), (1160, 540)], 220, YEL, f=eo(prog(t, 0.0, 0.35)), seed=1)
    ctext(c, "KORANG", 300, 470, 120, INK, rot=-5, sc=popin(t, 0.02), rgb=6 * decay(t, 0, 6) + 2, dots=True)
    ctext(c, "PERNAH TAK?", 640, 610, 96, WHITE, rot=-3, sc=popin(t, 0.34), stroke=14, stroke_col=INK)
    lvl = 1 - eio(prog(t, 0.9, 0.9))
    dx, dy, dr = boil(t, 2)
    c.save()
    c.translate(CX + dx, 900 + dy)
    c.rotate(dr - 4 + 3 * math.sin(t * 25) * decay(t, 1.66, 4))
    battery(c, 0, 0, 260 * popin(t, 0.92), lvl)
    c.restore()
    if t >= 1.5:
        for i in range(3):
            u = (t - 1.5 - i * 0.18) % 0.9
            c.drawCircle(CX + 280 + i * 30, 790 + u * 260, 16, P(CYN, 1 - u / 0.9))
    if t >= 1.62:
        splat(c, CX, 1140, 330, MAG, prog(t, 1.62, 0.25), seed=3)
        burst(c, CX, 1140, 300, YEL, prog(t, 1.66, 0.22), seed=1, rot=8)
        stamp(c, "PENAT", CX - 10, 1085, 150, t, 1.66, RED, rot=-7, seed=1, dots=True)
        stamp(c, "GILA!", CX + 40, 1220, 130, t, 2.24, INK, rot=5, seed=2)


def s_lenguh(c, t):  # 3.05 - 5.55  "badan lenguh, rumah pula berhabuk"
    splat(c, 330, 520, 230, RED, prog(t, 3.1, 0.25), seed=7, a=0.9)
    stamp(c, "LENGUH!", 400, 520, 150, t, 3.12, WHITE, rot=-8, seed=5, stroke=16, stroke_col=INK)
    for i, (bx, by, ang) in enumerate([(700, 390, 20), (760, 560, -10), (180, 330, 200)]):
        k = popin(t, 3.25 + i * 0.07)
        if k > 0:
            dx, dy, _ = boil(t, 40 + i, 6)
            c.save()
            c.translate(bx + dx, by + dy)
            c.rotate(ang)
            c.scale(k, k)
            z = skia.Path()
            z.moveTo(-60, -10)
            z.lineTo(-10, -40)
            z.lineTo(-5, 0)
            z.lineTo(60, -30)
            c.drawPath(z, P(INK, 1, stroke=26))
            c.drawPath(z, P(YEL, 1, stroke=13))
            c.restore()
    f = eio(prog(t, 4.2, 0.45))
    dx, dy, dr = boil(t, 9, 2)
    hp = partial(house_path(CX + dx, 1060 + dy, 460), f)
    c.drawPath(hp, P(INK, 1, stroke=24))
    if t >= 4.6:
        r = np.random.default_rng(5)
        for i in range(16):
            u = t - 4.6 - i * 0.03
            if u <= 0:
                continue
            ang = r.uniform(0, 2 * math.pi)
            d = 120 + 340 * eo(clamp(u / 0.8))
            x, y = CX + math.cos(ang) * d, 1080 + math.sin(ang) * d * 0.6 - u * 40
            rr = r.uniform(40, 90) * eo(clamp(u * 3))
            c.drawCircle(x + 6, y + 8, rr, P(INK, 0.25))
            c.drawCircle(x, y, rr, P(GREY, 0.85))
            c.drawCircle(x - rr * 0.3, y - rr * 0.3, rr * 0.35, P("#B9B3A8", 0.9))
    stamp(c, "BERHABUK", CX, 1380, 130, t, 4.7, GREY, rot=4, seed=6, stroke=14, stroke_col=WHITE, dots=True)


def s_fikir(c, t):  # 5.55 - 9.1  "then terfikir, bilalah aku nak hidup selesa sikit"
    for i, (bx, by, br) in enumerate([(250, 1330, 26), (320, 1240, 42), (420, 1130, 60)]):
        k = popin(t, 5.6 + i * 0.08)
        c.drawCircle(bx + 6, by + 8, br * k + 6, P(INK))
        c.drawCircle(bx, by, br * k, P(WHITE))
        c.drawCircle(bx, by, br * k, P(INK, stroke=6))
    k = popin(t, 5.84, 0.4)
    dx, dy, _ = boil(t, 12, 3)
    if k > 0:
        c.save()
        c.translate(CX + dx, 760 + dy)
        c.scale(k, k)
        cloud(c, 0, 0, 760)
        c.restore()
    if t < 7.1:
        q = popin(t, 5.95)
        for i, x in enumerate((-160, 0, 160)):
            ctext(c, "?", CX + x + dx, 740 + 20 * math.sin(t * 6 + i), 190, [MAG, BLU, RED][i],
                  rot=(i - 1) * 12, sc=popin(t, 5.95 + i * 0.12), dots=True)
        del q
    else:
        stamp(c, "BILALAH...", CX, 600, 96, t, 7.1, INK, rot=-4, seed=8)
        if t >= 7.72:
            brush(c, [(CX - 330, 780), (CX, 770), (CX + 330, 785)], 150, YEL, f=eo(prog(t, 7.7, 0.2)), seed=4)
        stamp(c, "HIDUP SELESA", CX, 775, 110, t, 7.72, INK, rot=-2, seed=9)
        stamp(c, "SIKIT", CX + 200, 930, 90, t, 8.36, MAG, rot=8, seed=10, stroke=12, stroke_col=WHITE)
        for i in range(5):
            ang = t * 2 + i * 1.25
            sparkle(c, CX + math.cos(ang) * 420, 760 + math.sin(ang) * 260, 30 * popin(t, 7.9 + i * 0.05),
                    [YEL, CYN, MAG][i % 3], rot=t * 90)


def s_dulu(c, t):  # 9.1 - 11.1  "dulu saya pun macam tu,"
    c.drawRect(skia.Rect.MakeWH(W, H), P("#5B4A38", 0.35))
    for i in range(6):
        y = (i * 340 + t * 900) % (H + 200) - 100
        c.drawRect(skia.Rect.MakeXYWH(0, y, W, 6), P(WHITE, 0.18))
    k = popin(t, 9.14)
    dx, dy, dr = boil(t, 13, 4, 1.5)
    ctext(c, "DULU", CX + dx, 700 + dy, 300, WHITE, rot=-6 + dr, sc=k, rgb=10, stroke=18, stroke_col=INK, dots=True)
    if t >= 9.3:
        a = 0.6 + 0.4 * (int(t * 4) % 2)
        c.drawCircle(160, 300, 26, P(RED, a))
        ctext(c, "REWIND", 330, 300, 70, WHITE, a=a, shadow=True)
        for i in range(2):
            p = skia.Path()
            x0 = 830 + i * 70
            p.moveTo(x0, 300)
            p.lineTo(x0 + 70, 260)
            p.lineTo(x0 + 70, 340)
            p.close()
            c.drawPath(p, P(WHITE, a))
    label(c, "SAYA PUN MACAM TU", CX, 1050, t, 9.62, 84, CYN, INK, seed=14, rot=3)


def s_paip(c, t):  # 11.1 - 12.3  "air paip keruh,"
    dx, dy, _ = boil(t, 16, 2)
    ox, oy, sq, k = drop_in(t, 11.1, 0.3, (-900, 0))
    c.save()
    c.translate(ox + dx, oy + dy)
    # pipe + tap
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-40, 380, 640, 110), 20, 20), P(INK))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-50, 370, 640, 110), 20, 20), P("#C9CED6"))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-50, 370, 640, 110), 20, 20), P(INK, stroke=9))
    path = skia.Path()
    path.moveTo(560, 425)
    path.quadTo(700, 425, 700, 560)
    c.drawPath(path, P(INK, stroke=118))
    c.drawPath(path, P("#C9CED6", stroke=100, cap=False))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(440, 300, 70, 80), 12, 12), P(INK))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(380, 270, 190, 44), 22, 22), P(RED))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(380, 270, 190, 44), 22, 22), P(INK, stroke=8))
    c.restore()
    if t > 11.3:
        for i in range(5):
            u = ((t - 11.3) * 1.6 + i * 0.2) % 1.0
            y = 630 + u * 520
            p = skia.Path()
            p.moveTo(700, y - 50)
            p.cubicTo(730, y, 735, y + 30, 700, y + 32)
            p.cubicTo(665, y + 30, 670, y, 700, y - 50)
            c.drawPath(p, P(INK, stroke=7))
            c.drawPath(p, P("#8A5A2B"))
        splat(c, 700, 1210, 200, "#8A5A2B", prog(t, 11.45, 0.3), seed=17, a=0.95)
    stamp(c, "AIR PAIP", 330, 760, 110, t, 11.16, INK, rot=-5, seed=18, stroke=12, stroke_col=WHITE)
    stamp(c, "KERUH!", 700, 1200, 140, t, 11.54, YEL, rot=6, seed=19, stroke=16, stroke_col=INK)


def s_berat(c, t):  # 12.3 - 14.0  "udara dalam rumah rasa berat"
    r = np.random.default_rng(21)
    for i in range(14):
        k = eo(prog(t, 12.3 + i * 0.03, 0.4))
        x = r.uniform(80, 1000) + math.sin(t * 1.5 + i) * 40
        y = r.uniform(300, 1300) + math.cos(t * 1.2 + i) * 30
        rr = r.uniform(110, 220) * k
        c.drawCircle(x + 10, y + 12, rr, P(INK, 0.18))
        c.drawCircle(x, y, rr, P(["#9C978E", "#B5AFA4", "#7F7A72"][i % 3], 0.75))
    for i in range(4):
        path = skia.Path()
        ang0 = t * 2 + i * 1.6
        for j in range(30):
            a = ang0 + j * 0.2
            rr = 80 + j * 9
            x, y = CX + math.cos(a) * rr, 760 + math.sin(a) * rr * 0.7
            path.moveTo(x, y) if j == 0 else path.lineTo(x, y)
        c.drawPath(path, P(INK, 0.35, stroke=8))
    stamp(c, "UDARA", CX, 560, 150, t, 12.32, WHITE, rot=-5, seed=22, stroke=16, stroke_col=INK)
    ox, oy, sq, k = drop_in(t, 13.3, 0.22, (0, -900))
    if t >= 13.3:
        c.save()
        c.translate(CX + ox, 940 + oy)
        c.scale(sq[0] * 1.1, sq[1] / 1.1)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-250, -40, 500, 270), 40, 40), P(INK))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-262, -54, 500, 270), 40, 40), P("#3A3550"))
        c.drawCircle(-6, -100, 80, P(INK, stroke=36))
        ctext(c, "BERAT", -10, 80, 150, YEL, shadow=False, rgb=6)
        c.restore()
        if t < 13.6:
            speed_lines(c, CX, 1000, 400, 1200, 40, INK, 0.2, seed=2, t=t)


def mattress(c, x, y, w, h, sag, a=1.0, fill="#F4F1EA", springs=0.0, t=0.0):
    def top(u):
        return -h / 2 + sag * math.sin(math.pi * u)
    p = skia.Path()
    n = 24
    p.moveTo(x - w / 2, y + top(0))
    for i in range(1, n + 1):
        u = i / n
        p.lineTo(x - w / 2 + w * u, y + top(u))
    p.lineTo(x + w / 2, y + h / 2)
    p.lineTo(x - w / 2, y + h / 2)
    p.close()
    c.save()
    c.translate(12, 14)
    c.drawPath(p, P(INK, a))
    c.restore()
    c.drawPath(p, P(fill, a))
    c.save()
    c.clipPath(p, doAntiAlias=True)
    for i in range(-6, 14):
        x0 = x - w / 2 + i * 90
        c.drawLine(x0, y - h, x0 + 2 * h, y + h, P(INK, a * 0.25, stroke=4))
        c.drawLine(x0 + 2 * h, y - h, x0, y + h, P(INK, a * 0.25, stroke=4))
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, y + h * 0.18, w, h * 0.32), P("#3A3550", a))
    c.restore()
    c.drawPath(p, P(INK, a, stroke=8))
    if springs > 0:
        for i, sx in enumerate((-0.3, -0.05, 0.22, 0.38)):
            k = eob(clamp(springs * 2 - i * 0.3))
            if k <= 0:
                continue
            px = x + sx * w
            py = y + top(sx + 0.5) + 6
            z = skia.Path()
            z.moveTo(px, py)
            for j in range(1, 7):
                z.lineTo(px + (22 if j % 2 else -22) + 4 * math.sin(t * 30 + i), py - j * 22 * k)
            c.drawPath(z, P(INK, a, stroke=9))
            c.drawPath(z, P("#C9CED6", a, stroke=4))


def s_tilam_lama(c, t):  # 14.0 - 16.0  "tilam pula dah tak selesa,"
    stamp(c, "TILAM", CX, 470, 160, t, 14.04, INK, rot=-4, seed=24, dots=True)
    ox, oy, sq, k = drop_in(t, 14.0, 0.3, (0, 900))
    sag = 30 + 110 * eio(prog(t, 14.6, 0.5))
    dx, dy, _ = boil(t, 25, 2)
    mattress(c, CX + ox + dx, 860 + oy + dy, 820, 220, sag, springs=prog(t, 14.9, 0.6), t=t)
    if t >= 15.06:
        splat(c, CX, 1200, 230, RED, prog(t, 15.0, 0.25), seed=26)
        stamp(c, "TAK SELESA", CX, 1200, 120, t, 15.06, WHITE, rot=5, seed=27, stroke=14, stroke_col=INK)
        for i, (xx, yy) in enumerate(((230, 680), (860, 700))):
            k = popin(t, 15.2 + i * 0.1)
            c.drawLine(xx - 45 * k, yy - 45 * k, xx + 45 * k, yy + 45 * k, P(RED, stroke=22))
            c.drawLine(xx + 45 * k, yy - 45 * k, xx - 45 * k, yy + 45 * k, P(RED, stroke=22))


def s_mahal(c, t):  # 16.0 - 18.18  "nak upgrade semua rasa mahal sangat"
    k = eo(prog(t, 16.0, 0.4))
    path = skia.Path()
    path.moveTo(170, 1100)
    path.lineTo(400, 880)
    path.lineTo(560, 960)
    path.lineTo(860, 560)
    pp = partial(path, k)
    c.drawPath(pp, P(INK, stroke=40))
    c.drawPath(pp, P(GRN, stroke=24))
    if k > 0.95:
        ah = skia.Path()
        ah.moveTo(905, 500)
        ah.lineTo(790, 545)
        ah.lineTo(880, 630)
        ah.close()
        c.drawPath(ah, P(INK, stroke=14))
        c.drawPath(ah, P(GRN))
    stamp(c, "UPGRADE?", 380, 450, 120, t, 16.06, INK, rot=-6, seed=28, stroke=12, stroke_col=WHITE)
    if t >= 17.2:
        burst(c, CX, 1080, 340, YEL, prog(t, 17.22, 0.22), seed=5, rot=t * 20)
        swing = 14 * math.sin((t - 17.26) * 9) * decay(t, 17.26, 2.5)
        price_tag(c, CX, 1080, 300 * popin(t, 17.26), "RM$$$", -8 + swing)
        stamp(c, "MAHAL!", CX, 1370, 150, t, 17.26, RED, rot=-4, seed=29, stroke=16, stroke_col=WHITE, dots=True)
        r = np.random.default_rng(30)
        for i in range(10):
            u = t - 17.3 - i * 0.03
            if u <= 0:
                continue
            x = CX + r.uniform(-1, 1) * 700 * u
            y = 1080 - r.uniform(400, 900) * u + 900 * u * u
            c.save()
            c.translate(x, y)
            c.rotate(r.uniform(-60, 60) + u * 300)
            c.drawRect(skia.Rect.MakeXYWH(-46, -24, 92, 48), P(INK))
            c.drawRect(skia.Rect.MakeXYWH(-50, -28, 92, 48), P(GRN))
            ctext(c, "$", -4, -4, 34, INK, shadow=False)
            c.restore()


def s_jumpa(c, t):  # 18.18 - 21.14  "tapi satu hari, saya jumpa Coway,"
    stamp(c, "TAPI...", 330, 420, 130, t, 18.18, INK, rot=-8, seed=31, dots=True)
    if t >= 18.85:
        for i in range(16):
            ang = i * math.pi / 8 + t * 0.4
            p = skia.Path()
            p.moveTo(CX, 900)
            p.lineTo(CX + math.cos(ang - 0.08) * 1400, 900 + math.sin(ang - 0.08) * 1400)
            p.lineTo(CX + math.cos(ang + 0.08) * 1400, 900 + math.sin(ang + 0.08) * 1400)
            p.close()
            c.drawPath(p, P(YEL, 0.35 * eo(prog(t, 18.85, 0.4))))
        stamp(c, "SATU HARI", 640, 600, 110, t, 18.9, WHITE, rot=4, seed=32, stroke=14, stroke_col=INK)
    if t >= 19.9:
        stamp(c, "JUMPA", CX, 760, 120, t, 19.98, CYN, rot=-3, seed=33, stroke=14, stroke_col=INK)
    if t >= 20.3:
        splat(c, CX, 1030, 380, MAG, prog(t, 20.3, 0.25), seed=34)
        burst(c, CX, 1030, 380, YEL, prog(t, 20.34, 0.22), seed=6, rot=-t * 15, n=15)
        stamp(c, "COWAY", CX, 1030, 230, t, 20.36, INK, rot=-5, seed=35, stroke=16, stroke_col=WHITE, dots=True)
        for i in range(8):
            ang = i * math.pi / 4 + 0.3
            k = popin(t, 20.42 + i * 0.02)
            sparkle(c, CX + math.cos(ang) * 470, 1030 + math.sin(ang) * 330, 36 * k, [CYN, MAG, WHITE][i % 3],
                    rot=t * 120)


PARADE = [  # name, label, start, backdrop colour, slam direction
    ("penapis-air", "PENAPIS AIR", 21.14, CYN, (-1, 0)),
    ("penapis-udara", "PENAPIS UDARA", 22.06, YEL, (1, 0)),
    ("kerusi-urut", "MASSAGE CHAIR", 22.98, MAG, (0, -1)),
    ("peti-sejuk", "PETI AIS", 24.12, CYN, (-1, 0)),
    ("washer-dryer", "WASHER DRYER", 25.04, YEL, (1, 0)),
    ("aircond", "AIRCON", 25.98, MAG, (0, -1)),
    ("set-tilam", "SET TILAM", 26.74, CYN, (-1, 0)),
    ("outdoor-filter", "OUTDOOR FILTER", 27.68, YEL, (1, 0)),
]
PARADE_END = 29.0


def make_parade(i):
    name, lab, t0, bgc, (dx0, dy0) = PARADE[i]
    t1 = PARADE[i + 1][2] if i + 1 < len(PARADE) else PARADE_END

    def s(c, t):
        u = t - t0
        style = i % 3
        if style == 0:
            splat(c, CX, 820, 380, bgc, prog(t, t0, 0.2), seed=40 + i)
        elif style == 1:
            burst(c, CX, 820, 430, bgc, prog(t, t0, 0.2), seed=40 + i, outline=MAG, rot=u * 25, n=14)
        else:
            brush(c, [(-60, 1050), (CX, 820), (W + 60, 560)], 420, bgc, f=eo(prog(t, t0, 0.18)), seed=40 + i)
        c.save()
        c.translate(CX, 820)
        c.rotate(-u * 12)
        c.drawImageRect(HALFTONES[i % 4], skia.Rect.MakeXYWH(-420, -420, 840, 840),
                        skia.Rect.MakeXYWH(-420, -420, 840, 840), SAMP, tint(INK, 0.22))
        c.restore()
        k = prog(t, t0, 0.2)
        e = eo(k)
        ox, oy = dx0 * 1100 * (1 - e), dy0 * 1300 * (1 - e)
        if k < 1:
            motion_streaks(c, CX + ox, 820 + oy, dx0 * -1 or 0.001, dy0 * -1, 14, 600, INK, 0.5, seed=i)
        land = decay(t, t0 + 0.16, 10)
        wob = math.sin(u * 32) * land
        sq = (1 + 0.14 * wob, 1 - 0.14 * wob)
        bx, by, br = boil(t, 50 + i, 3, 1)
        h = 780 + 40 * u
        wmax = 900 + 40 * u
        product(c, name, CX + ox + bx, 820 + oy + by, h, rot=(-4 if i % 2 else 4) + br, sq=sq,
                rgb=26 * decay(t, t0, 5) + 4, wmax=wmax)
        # counter badge
        kb = popin(t, t0 + 0.05)
        c.save()
        c.translate(150, 330)
        c.scale(kb, kb)
        c.drawCircle(8, 10, 78, P(INK))
        c.drawCircle(0, 0, 78, P(RED))
        c.drawCircle(0, 0, 78, P(INK, stroke=7))
        ctext(c, f"{i + 1:02d}", 0, 0, 74, WHITE, shadow=False)
        c.restore()
        label(c, lab, CX, 1330, t, t0 + 0.08, 104 if len(lab) < 12 else 92, INK, WHITE, seed=60 + i,
              rot=-3 if i % 2 else 3)
        for j in range(4):
            ang = j * math.pi / 2 + i + u * 2
            sparkle(c, CX + math.cos(ang) * 470, 820 + math.sin(ang) * 470, 30 * popin(t, t0 + 0.15 + j * 0.04),
                    [YEL, CYN, MAG, WHITE][j], rot=u * 200)
    return (t0, t1, s)


GRID = ["penapis-air", "penapis-udara", "kerusi-urut", "peti-sejuk", "washer-dryer", "aircond",
        "set-tilam", "outdoor-filter", "penapis-udara-lama"]


def s_semua(c, t):  # 29.0 - 31.2  "semua dalam satu je nama"
    for j, name in enumerate(GRID):
        gx, gy = 200 + (j % 3) * 340, 450 + (j // 3) * 330
        t0 = 29.0 + j * 0.06
        k = prog(t, t0, 0.3)
        if k <= 0:
            continue
        ang = j * 0.7
        ox, oy = math.cos(ang) * 1200 * (1 - eo(k)), math.sin(ang) * 1200 * (1 - eo(k))
        bx, by, br = boil(t, 70 + j, 3, 2)
        pull = eio(prog(t, 30.55, 0.3))
        x = gx + ox + bx + (CX - gx) * pull * 0.15
        y = gy + oy + by + (900 - gy) * pull * 0.15
        product(c, name, x, y, 270, rot=br + (j % 3 - 1) * 5, wmax=290, rgb=10 * decay(t, t0, 6))
    stamp(c, "SEMUA", CX, 300, 120, t, 29.06, INK, rot=-4, seed=80, stroke=12, stroke_col=WHITE)
    if t >= 30.6:
        c.drawRect(skia.Rect.MakeWH(W, H), P(PAPER, 0.5 * eo(prog(t, 30.6, 0.2))))
        burst(c, CX, 860, 360, YEL, prog(t, 30.64, 0.2), seed=82, rot=t * 30, n=15)
        stamp(c, "COWAY", CX, 860, 220, t, 30.68, INK, rot=-6, seed=83, stroke=16, stroke_col=WHITE, dots=True)
    if t >= 30.1:
        stamp(c, "DALAM 1 NAMA", CX, 1300, 100, t, 30.12, WHITE, rot=3, seed=81, stroke=14, stroke_col=INK)


def glass(c, x, y, s, lvl, a=1.0):
    p = skia.Path()
    p.moveTo(x - s * 0.42, y - s * 0.6)
    p.lineTo(x + s * 0.42, y - s * 0.6)
    p.lineTo(x + s * 0.32, y + s * 0.6)
    p.lineTo(x - s * 0.32, y + s * 0.6)
    p.close()
    c.save()
    c.clipPath(p, doAntiAlias=True)
    c.drawRect(skia.Rect.MakeXYWH(x - s, y + s * 0.6 - s * 1.2 * lvl, 2 * s, 2 * s), P("#7FD8FF", a))
    c.drawRect(skia.Rect.MakeXYWH(x - s * 0.25, y - s * 0.6, s * 0.12, s * 1.2), P(WHITE, a * 0.6))
    c.restore()
    c.drawPath(p, P(INK, a, stroke=9))


def s_bersih(c, t):  # 31.2 - 33.0  "sekarang air minum bersih,"
    stamp(c, "SEKARANG", CX, 330, 130, t, 31.2, WHITE, rot=-4, seed=90, stroke=14, stroke_col=INK, dots=True)
    splat(c, 360, 850, 330, CYN, prog(t, 31.25, 0.25), seed=91)
    ox, oy, sq, k = drop_in(t, 31.3, 0.28, (-900, 0))
    bx, by, br = boil(t, 92, 3, 1)
    product(c, "penapis-air", 360 + ox + bx, 850 + oy + by, 640, rot=-3 + br, sq=sq, rgb=18 * decay(t, 31.3, 5) + 3)
    gk = popin(t, 31.78)
    if gk > 0:
        c.save()
        c.translate(820, 930)
        c.scale(gk, gk)
        glass(c, 0, 0, 260, eo(prog(t, 31.85, 0.6)))
        c.restore()
        for i in range(6):
            ang = t * 3 + i
            sparkle(c, 820 + math.cos(ang) * 210, 900 + math.sin(ang) * 260, 26 * popin(t, 32.3 + i * 0.03),
                    [WHITE, CYN, YEL][i % 3], rot=t * 150)
    if t >= 32.3:
        check(c, 860, 600, 200, eo(prog(t, 32.3, 0.25)))
        stamp(c, "BERSIH", CX, 1300, 150, t, 32.3, BLU, rot=4, seed=93, stroke=16, stroke_col=WHITE)


def s_segar(c, t):  # 33.0 - 34.1  "udara segar,"
    for i in range(5):
        y0 = 450 + i * 200
        pts = [(-100 + (t - 33.0) * 900 - 300, y0)]
        path = skia.Path()
        path.moveTo(-100, y0)
        for j in range(1, 30):
            x = -100 + j * 45
            path.lineTo(x, y0 + 40 * math.sin(j * 0.45 + t * 6 + i))
        f = eo(prog(t, 33.0 + i * 0.05, 0.5))
        c.drawPath(partial(path, f), P(CYN, 0.8, stroke=18))
        c.drawPath(partial(path, f), P(WHITE, 0.9, stroke=6))
        del pts
    burst(c, CX, 820, 380, CYN, prog(t, 33.02, 0.2), seed=95, outline=YEL, rot=t * 20)
    ox, oy, sq, k = drop_in(t, 33.04, 0.25, (900, 0))
    bx, by, br = boil(t, 96, 3, 1)
    product(c, "penapis-udara-lama", CX + ox + bx, 820 + oy + by, 700, rot=3 + br, sq=sq,
            rgb=20 * decay(t, 33.04, 5) + 3)
    stamp(c, "UDARA", 300, 330, 110, t, 33.06, INK, rot=-6, seed=97, stroke=12, stroke_col=WHITE)
    stamp(c, "SEGAR!", CX, 1300, 160, t, 33.34, GRN, rot=-3, seed=98, stroke=16, stroke_col=INK, dots=True)


def s_relaks(c, t):  # 34.1 - 36.34  "balik kerja boleh terus duduk massage chair"
    brush(c, [(-60, 1000), (CX, 900), (W + 60, 760)], 520, MAG, f=eo(prog(t, 34.1, 0.25)), seed=100)
    c.drawImageRect(HALFTONES[3], skia.Rect.MakeWH(W, H), skia.Rect.MakeWH(W, H), SAMP, tint(WHITE, 0.35))
    stamp(c, "BALIK KERJA", CX, 330, 110, t, 34.12, INK, rot=-4, seed=101, stroke=12, stroke_col=WHITE)
    ox, oy, sq, k = drop_in(t, 34.6, 0.3, (0, -1200))
    vib = 5 * math.sin(t * 70) if t > 35.4 else 0
    bx, by, br = boil(t, 102, 2, 0.8)
    product(c, "kerusi-urut", CX + ox + bx + vib, 860 + oy + by, 700, rot=br, sq=sq,
            rgb=16 * decay(t, 34.6, 5) + 3)
    if t > 35.4:
        for i in range(6):
            side = -1 if i % 2 else 1
            x = CX + side * (390 + 20 * (i // 2))
            y = 700 + (i // 2) * 120
            z = skia.Path()
            z.moveTo(x, y)
            for j in range(1, 5):
                z.lineTo(x + side * j * 22, y + (14 if j % 2 else -14) * (1 + 0.3 * math.sin(t * 40)))
            c.drawPath(z, P(INK, stroke=8))
        stamp(c, "RELAKS~", CX, 1300, 150, t, 35.5, YEL, rot=3, seed=103, stroke=16, stroke_col=INK)
        for i in range(4):
            u = (t - 35.6 - i * 0.2) % 1.2
            if t - 35.6 - i * 0.2 > 0:
                heart(c, CX + 300 - i * 40 + 30 * math.sin(u * 6), 560 - u * 250, 34, MAG, 1 - u / 1.2)
    elif t > 34.9:
        stamp(c, "TERUS DUDUK", CX, 1300, 110, t, 34.9, WHITE, rot=3, seed=104, stroke=14, stroke_col=INK)


def s_lena(c, t):  # 36.34 - 37.86  "tidur pun lena,"
    c.drawRect(skia.Rect.MakeWH(W, H), P(NAVY, 0.88 * eo(prog(t, 36.3, 0.2))))
    c.drawImageRect(HALFTONES[2], skia.Rect.MakeWH(W, H), skia.Rect.MakeWH(W, H), SAMP, tint(BLU, 0.5))
    r = np.random.default_rng(110)
    for i in range(18):
        x, y = r.uniform(40, 1040), r.uniform(220, 1300)
        sparkle(c, x, y, r.uniform(10, 24) * (0.6 + 0.4 * math.sin(t * 5 + i)) * popin(t, 36.4 + i * 0.02),
                YEL, rot=0)
    mk = popin(t, 36.4)
    c.drawCircle(860, 330, 110 * mk, P(YEL))
    c.drawCircle(810, 300, 100 * mk, P(NAVY))
    ox, oy, sq, k = drop_in(t, 36.4, 0.28, (0, 900))
    bx, by, br = boil(t, 111, 2, 0.6)
    product(c, "set-tilam", CX + ox + bx, 880 + oy + by, 620, rot=br, sq=sq, rgb=14 * decay(t, 36.4, 5) + 3,
            wmax=900)
    for i in range(3):
        u = (t - 36.7 - i * 0.25)
        if u > 0:
            u = u % 1.2
            ctext(c, "Z", CX + 260 + i * 70 + u * 60, 620 - i * 80 - u * 200, 70 + i * 26, WHITE, a=1 - u / 1.2,
                  rot=-12, stroke=10, stroke_col=INK)
    stamp(c, "TIDUR", 300, 330, 110, t, 36.34, WHITE, rot=-6, seed=112, stroke=12, stroke_col=INK)
    stamp(c, "LENA", CX, 1300, 190, t, 37.1, YEL, rot=-4, seed=113, stroke=16, stroke_col=INK, dots=True)


def s_lain(c, t):  # 37.86 - 39.16  "hidup terus rasa lain"
    for i in range(18):
        ang = i * math.pi / 9 + t * 0.6
        p = skia.Path()
        p.moveTo(CX, 820)
        p.lineTo(CX + math.cos(ang - 0.09) * 1500, 820 + math.sin(ang - 0.09) * 1500)
        p.lineTo(CX + math.cos(ang + 0.09) * 1500, 820 + math.sin(ang + 0.09) * 1500)
        p.close()
        c.drawPath(p, P([YEL, CYN, MAG][i % 3], 0.5))
    k = popin(t, 37.9, 0.35)
    bt = 1 + 0.08 * math.sin(t * 14)
    c.save()
    c.translate(CX, 820)
    c.scale(k * bt, k * bt)
    heart(c, 0, 0, 330, RED)
    c.restore()
    stamp(c, "HIDUP", CX, 760, 150, t, 37.86, WHITE, rot=-6, seed=120, stroke=16, stroke_col=INK)
    stamp(c, "RASA LAIN!", CX, 1300, 140, t, 38.52, YEL, rot=4, seed=121, stroke=16, stroke_col=INK, dots=True)
    confetti(c, t, 38.52, 50, seed=122)


def s_rm20(c, t):  # 39.16 - 42.9  "dan bulan ni, semua produk Coway cuma RM20 je"
    if t < 41.5:
        ck = popin(t, 39.58)
        calendar(c, CX, 560, 380 * ck, "BULAN", "NI", rot=-5 + 3 * math.sin(t * 3))
    if t >= 40.6:
        ring = eo(prog(t, 40.6, 0.4))
        for j, name in enumerate(GRID):
            ang = j * 2 * math.pi / len(GRID) + t * 1.4
            rr = 400 * ring
            x, y = CX + math.cos(ang) * rr, 900 + math.sin(ang) * rr * 0.75
            product(c, name, x, y, 190 * ring, rot=math.sin(t * 3 + j) * 8, wmax=220, shadow=0.7)
        if t < 41.55:
            stamp(c, "SEMUA PRODUK", CX, 1270, 104, t, 40.64, WHITE, rot=-3, seed=130, stroke=14, stroke_col=INK)
    if t >= 41.5:
        speed_lines(c, CX, 900, 380, 1300, 60, INK, 0.3, seed=7, t=t)
        splat(c, CX, 900, 420, MAG, prog(t, 41.5, 0.22), seed=131)
        burst(c, CX, 900, 400, YEL, prog(t, 41.54, 0.2), seed=132, rot=-t * 20, n=16)
        stamp(c, "CUMA", CX - 230, 650, 100, t, 41.3, WHITE, rot=-10, seed=133, stroke=12, stroke_col=INK)
        stamp(c, "RM20", CX, 920, 290, t, 41.58, RED, rot=-6, seed=134, stroke=18, stroke_col=WHITE, dots=True)
        stamp(c, "JE!", CX + 330, 1130, 160, t, 42.28, INK, rot=12, seed=135, stroke=14, stroke_col=WHITE)
        confetti(c, t, 41.58, 80, seed=136)


def s_yasemua(c, t):  # 42.9 - 44.14  "ya, semua"
    i = int((t - 42.9) * 15)
    cols = [YEL, CYN, MAG, RED]
    c.drawRect(skia.Rect.MakeWH(W, H), P(cols[(i // 2) % 4], 0.85))
    c.drawImageRect(HALFTONES[i % 4], skia.Rect.MakeWH(W, H), skia.Rect.MakeWH(W, H), SAMP, tint(INK, 0.3))
    name = GRID[(i // 2) % len(GRID)]
    product(c, name, CX, 820, 760, rot=(i % 3 - 1) * 5, rgb=12, wmax=880)
    stamp(c, "YA,", 260, 360, 150, t, 42.9, WHITE, rot=-10, seed=140, stroke=16, stroke_col=INK)
    stamp(c, "SEMUA!", CX, 1300, 200, t, 43.52, WHITE, rot=-4, seed=141, stroke=18, stroke_col=INK, dots=True)


def s_ingat(c, t):  # 44.14 - 47.58  "tapi ingat, promo ni last untuk bulan ni sahaja"
    hazard(c, 200, 90, t)
    hazard(c, 1260, 90, -t)
    if t >= 44.5:
        flash = 0.5 + 0.5 * math.sin(t * 18)
        c.drawCircle(CX, 520, 300, P(RED, 0.15 * flash, blur=60))
        k = popin(t, 44.56)
        tri = skia.Path()
        tri.moveTo(CX, 520 - 150 * k)
        tri.lineTo(CX + 165 * k, 520 + 120 * k)
        tri.lineTo(CX - 165 * k, 520 + 120 * k)
        tri.close()
        c.save()
        c.translate(10, 12)
        c.drawPath(tri, P(INK))
        c.restore()
        c.drawPath(tri, P(RED))
        c.drawPath(tri, P(INK, stroke=10))
        ctext(c, "!", CX, 545, 190 * k, WHITE, shadow=False)
        stamp(c, "INGAT!", CX, 760, 140, t, 44.56, INK, rot=-4, seed=150, stroke=14, stroke_col=WHITE)
    if t >= 45.3:
        stamp(c, "PROMO", 330, 950, 120, t, 45.32, WHITE, rot=-8, seed=151, stroke=14, stroke_col=INK)
        if t >= 45.7:
            splat(c, 760, 960, 170, RED, prog(t, 45.7, 0.2), seed=152)
            stamp(c, "LAST!", 760, 960, 140, t, 45.72, WHITE, rot=8, seed=153, stroke=12, stroke_col=INK)
    if t >= 46.3:
        label(c, "BULAN NI SAHAJA", CX, 1150, t, 46.32, 92, INK, YEL, seed=154, rot=-2)


def s_jangan(c, t):  # 47.58 - 50.32  "jangan tunggu bulan depan, nanti harga dah tak sama"
    stamp(c, "JANGAN TUNGGU!", CX, 330, 110, t, 47.58, RED, rot=-4, seed=160, stroke=14, stroke_col=WHITE)
    if t < 49.0:
        flip = eio(prog(t, 48.1, 0.35))
        c.save()
        c.translate(CX, 780)
        c.scale(1, 1 - 2 * min(flip, 0.5) if flip < 0.5 else 2 * (flip - 0.5))
        if flip < 0.5:
            calendar(c, 0, 0, 420, "BULAN", "NI", header=GRN)
        else:
            calendar(c, 0, 0, 420, "BULAN", "DEPAN", header=GREY)
        c.restore()
        if flip >= 1:
            k = eo(prog(t, 48.45, 0.2))
            c.drawLine(CX - 260, 560, CX - 260 + 520 * k, 560 + 480 * k, P(RED, stroke=30))
            c.drawLine(CX + 260, 560, CX + 260 - 520 * k, 560 + 480 * k, P(RED, stroke=30))
    else:
        swing = 10 * math.sin((t - 49.04) * 8) * decay(t, 49.04, 2)
        price_tag(c, 420, 780, 250 * popin(t, 49.04), "RM20", -10 + swing, fill=GRN)
        ak = eo(prog(t, 49.2, 0.35))
        path = skia.Path()
        path.moveTo(620, 1050)
        path.lineTo(900, 520)
        c.drawPath(partial(path, ak), P(INK, stroke=44))
        c.drawPath(partial(path, ak), P(RED, stroke=26))
        if ak > 0.95:
            ah = skia.Path()
            ah.moveTo(930, 460)
            ah.lineTo(820, 540)
            ah.lineTo(950, 600)
            ah.close()
            c.drawPath(ah, P(INK, stroke=12))
            c.drawPath(ah, P(RED))
        ctext(c, "???", 860, 820, 120, RED, rot=10, sc=popin(t, 49.5), stroke=12, stroke_col=WHITE)
        stamp(c, "HARGA TAK SAMA", CX, 1250, 110, t, 49.2, WHITE, rot=3, seed=161, stroke=14, stroke_col=INK)


def s_slot(c, t):  # 50.32 - 52.0  "slot promo pun terhad"
    stamp(c, "SLOT PROMO", CX, 430, 130, t, 50.32, INK, rot=-4, seed=170, stroke=12, stroke_col=WHITE, dots=True)
    n = 10
    filled = int(clamp((t - 50.4) / 0.85) * 9)
    pk = popin(t, 50.35)
    panel(c, CX, 800, 940 * pk, 230 * pk, WHITE)
    for i in range(n):
        x = CX - 405 + i * 90
        k = popin(t, 50.4 + i * 0.03)
        c.save()
        c.translate(x, 800)
        c.scale(k, k)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-35, -70, 70, 140), 12, 12),
                    P(RED if i < filled else "#DDD6C8"))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-35, -70, 70, 140), 12, 12), P(INK, stroke=6))
        c.restore()
    if filled >= 9:
        a = 0.5 + 0.5 * math.sin(t * 25)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(CX + 405 - 45, 720, 90, 160), 16, 16),
                    P(YEL, a, stroke=10))
        ctext(c, "1 LAGI!", CX + 300, 1000, 70, RED, rot=-6, sc=popin(t, 51.25), stroke=10, stroke_col=WHITE)
    stamp(c, "TERHAD!", CX, 1220, 180, t, 51.2, RED, rot=-5, seed=171, stroke=18, stroke_col=WHITE, dots=True)


def phone(c, x, y, s, a=1.0):
    w, h = 560 * s, 1000 * s
    panel(c, x, y, w, h, INK, a, r=70 * s, border=8)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - w / 2 + 22 * s, y - h / 2 + 22 * s, w - 44 * s,
                                                         h - 44 * s), 52 * s, 52 * s), P("#FBF8F1", a))


def bubble(c, x, y, txt, size, fill, fg, right, k):
    if k <= 0:
        return
    w = tw(txt, size, "xb") + 56
    h = size + 44
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    bx = -w if right else 0
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(bx + 6, -h / 2 + 7, w, h), 30, 30), P(INK))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(bx, -h / 2, w, h), 30, 30), P(fill))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(bx, -h / 2, w, h), 30, 30), P(INK, stroke=5))
    ctext(c, txt, bx + w / 2, 0, size, fg, "xb", shadow=False)
    c.restore()


def s_dm(c, t):  # 52.0 - 57.46  "sebelum terlepas, DM saya sekarang di @handle dan saya settlekan untuk awak"
    if t < 53.3:
        clock(c, CX, 800, 260 * popin(t, 52.0), t, 14)
        stamp(c, "SEBELUM", CX, 380, 120, t, 52.0, INK, rot=-5, seed=180, stroke=12, stroke_col=WHITE)
        stamp(c, "TERLEPAS!", CX, 1210, 150, t, 52.38, RED, rot=4, seed=181, stroke=16, stroke_col=WHITE, dots=True)
        return
    splat(c, CX, 820, 470, CYN, prog(t, 53.28, 0.25), seed=182)
    ox, oy, sq, k = drop_in(t, 53.3, 0.3, (0, 1300))
    c.save()
    c.translate(ox, oy)
    phone(c, CX, 830, 0.88)
    sx = CX - 220
    # header
    c.drawCircle(sx + 30, 470, 38, P(MAG))
    c.drawCircle(sx + 30, 470, 38, P(INK, stroke=5))
    ctext(c, "E", sx + 30, 470, 40, WHITE, "black", shadow=False)
    ctext(c, HANDLE, sx + 90, 470, 40, INK, "xb", shadow=False, align="l",
          a=clamp((t - 54.28) * 5) if t < 54.6 else 1.0)
    c.drawLine(sx - 10, 530, sx + 450, 530, P(INK, 0.3, stroke=4))
    bubble(c, CX + 220, 640, "Nak promo RM20!", 36, BLU, WHITE, True, popin(t, 54.9))
    bubble(c, CX + 220, 740, "Sempat lagi?", 36, BLU, WHITE, True, popin(t, 55.3))
    if 55.5 < t < 56.3:
        for i in range(3):
            c.drawCircle(sx + 40 + i * 34, 850, 12 + 4 * math.sin(t * 14 - i), P(GREY))
    bubble(c, sx - 10, 850, "Boleh! Saya settle", 36, YEL, INK, False, popin(t, 56.38))
    bubble(c, sx - 10, 950, "untuk awak!", 36, YEL, INK, False, popin(t, 56.9))
    c.restore()
    stamp(c, "DM SAYA", 300, 300, 120, t, 53.32, WHITE, rot=-7, seed=183, stroke=14, stroke_col=INK)
    stamp(c, "SEKARANG!", 760, 380, 100, t, 53.6, YEL, rot=6, seed=184, stroke=14, stroke_col=INK)
    if t >= 56.38:
        check(c, 880, 1180, 200, eo(prog(t, 56.38, 0.25)))


def s_end(c, t):  # 57.46 - 60  "rumah selesa bermula hari ni"
    f = eio(prog(t, 57.46, 0.5))
    brush(c, [(-80, 760), (CX, 700), (W + 80, 740)], 600, YEL, f=eo(prog(t, 57.46, 0.3)), seed=190)
    c.drawPath(partial(house_path(CX, 820, 760), f), P(INK, stroke=28))
    pos = [-255, -85, 85, 255]
    names = ["penapis-air", "kerusi-urut", "peti-sejuk", "penapis-udara"]
    for j, (px, name) in enumerate(zip(pos, names)):
        k = popin(t, 57.6 + j * 0.08)
        bx, by, br = boil(t, 191 + j, 2, 1)
        product(c, name, CX + px + bx, 1010 + by, 230 * k, rot=br, wmax=165 * k + 1)
    stamp(c, "RUMAH SELESA", CX, 330, 120, t, 57.46, INK, rot=-4, seed=192, stroke=14, stroke_col=WHITE, dots=True)
    stamp(c, "BERMULA HARI NI!", CX, 1260, 100, t, 58.54, WHITE, rot=3, seed=193, stroke=14, stroke_col=INK)
    if t >= 59.0:
        k = popin(t, 59.0)
        c.save()
        c.translate(CX, 1420)
        c.scale(k, k)
        panel(c, 0, 0, 640, 110, MAG, r=55)
        ctext(c, f"DM {HANDLE}", 0, 0, 52, WHITE, "black", shadow=False)
        c.restore()


SCENES = [
    (0.0, 3.05, s_penat), (3.05, 5.55, s_lenguh), (5.55, 9.1, s_fikir), (9.1, 11.1, s_dulu),
    (11.1, 12.3, s_paip), (12.3, 14.0, s_berat), (14.0, 16.0, s_tilam_lama), (16.0, 18.18, s_mahal),
    (18.18, 21.14, s_jumpa),
    *[make_parade(i) for i in range(len(PARADE))],
    (29.0, 31.2, s_semua), (31.2, 33.0, s_bersih), (33.0, 34.1, s_segar), (34.1, 36.34, s_relaks),
    (36.34, 37.86, s_lena), (37.86, 39.16, s_lain), (39.16, 42.9, s_rm20), (42.9, 44.14, s_yasemua),
    (44.14, 47.58, s_ingat), (47.58, 50.32, s_jangan), (50.32, 52.0, s_slot), (52.0, 57.46, s_dm),
    (57.46, DUR + 1, s_end),
]
WIPES = [(9.1, MAG), (18.18, CYN), (31.2, YEL), (39.16, MAG), (44.14, CYN), (52.0, YEL), (57.46, MAG)]
FLASHES = [20.36, 30.68, 41.58]
IMPACTS = ([(1.66, 22), (3.12, 16), (4.7, 12), (11.54, 14), (13.34, 26), (15.06, 14), (17.26, 22), (20.36, 30),
            (30.68, 22), (32.3, 10), (33.34, 12), (37.1, 12), (41.58, 34), (42.28, 14), (43.52, 16), (45.72, 18),
            (47.58, 14), (51.2, 18), (53.32, 14), (56.38, 10), (58.54, 14)]
           + [(p[2] + 0.16, 18) for p in PARADE])
BOUNDS = sorted({s[0] for s in SCENES})


# ------------------------------------------------------------------ frame
def scene_index(t):
    for i, (t0, t1, _) in enumerate(SCENES):
        if t0 <= t < t1:
            return i
    return len(SCENES) - 1


def draw_bg(c, t, si):
    img = PAPERS[si % 2]
    c.drawImageRect(img, skia.Rect.MakeWH(W, H), SAMP)
    ht = HALFTONES[(si * 3) % 4]
    c.save()
    if si % 2:
        c.translate(W, 0)
        c.scale(-1, 1)
    drift = (t - SCENES[si][0]) * 12
    c.translate(0, -drift)
    c.drawImage(ht, 0, 0, SAMP, tint(INK, 0.16))
    c.restore()
    # thin strand lines like the sample
    r = np.random.default_rng(si + 500)
    for _ in range(2):
        x0 = r.uniform(0, W)
        c.drawLine(x0, -10, x0 + r.uniform(-500, 500), H * r.uniform(0.3, 0.7), P(WHITE, 0.55, stroke=3))


def camera(t):
    dx = dy = 0.0
    z = 1.0
    for t0, amp in IMPACTS:
        if t0 <= t < t0 + 0.5:
            d = decay(t, t0, 9)
            dx += amp * d * math.sin((t - t0) * 70)
            dy += amp * d * math.cos((t - t0) * 61)
            z += 0.03 * d * amp / 20
    # slow push-in within each scene + voice pulse
    si = scene_index(t)
    z += 0.015 * (t - SCENES[si][0]) + 0.012 * env(t)
    return dx, dy, z


def draw_wipe(c, t):
    for t0, colr in WIPES:
        u = (t - (t0 - 0.16)) / 0.36
        if 0 <= u <= 1:
            x = -900 + (W + 1800) * eio(u)
            brush(c, [(x - 700, H + 200), (x, CY), (x + 500, -200)], 1100, colr, seed=int(t0 * 10), edge=INK)


def draw_overlay(c, t, frame):
    for t0 in FLASHES:
        if t0 <= t < t0 + 0.1:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, 0.85 * (1 - (t - t0) / 0.1)))
    g = GRAIN[(frame // 2) % len(GRAIN)]
    p = skia.Paint()
    p.setAlphaf(0.07)
    p.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(g, skia.Rect.MakeWH(W, H), SAMP, p)
    # vignette
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.45), H * 0.75,
                                               [col(INK, 0), col(INK, 0), col(INK, 0.28)], [0, 0.6, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)


# ------------------------------------------------------------------ captions
WORDS = json.load(open(os.path.join(HERE, "captions.json")))
for _w in WORDS:
    if _w["w"] == "@HANDLE":
        _w["w"] = HANDLE


def build_chunks(words):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        brk = (nxt is None or w.get("br") or len(cur) >= 3 or w["w"][-1] in ".,?" or nxt["s"] - w["e"] > 0.3
               or len(txt) + len(nxt["w"]) > 16)
        if brk:
            chunks.append(cur)
            cur = []
    out = []
    for i, ch in enumerate(chunks):
        s = ch[0]["s"] - 0.06
        e = ch[-1]["e"] + 0.35
        if i + 1 < len(chunks):
            e = min(e, chunks[i + 1][0]["s"] - 0.06)
            e = max(e, ch[-1]["e"])
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)
CAP_Y = 1580


def clean(w):
    w = w.strip(".,?")
    return w if w.startswith("@") else w.upper()


def draw_captions(c, t):
    for s, e, ch in reversed(CHUNKS):
        if not (s <= t < e):
            continue
        size = 70
        f = font("black", size)
        gap = 22
        words = [clean(w["w"]) for w in ch]
        widths = [f.measureText(x) for x in words]
        act = [w["s"] - 0.03 <= t < w["e"] + 0.02 for w in ch]
        total = sum(widths) + gap * (len(ch) - 1)
        k = min(1.0, 960 / total)
        a_in = eo(prog(t, s, 0.1))
        c.save()
        c.translate(CX, CAP_Y)
        c.scale(k * (0.92 + 0.08 * eob(prog(t, s, 0.2))), k * (0.92 + 0.08 * eob(prog(t, s, 0.2))))
        c.translate(-CX, -CAP_Y)
        x = CX - total / 2
        xs = []
        for wd in widths:
            xs.append(x)
            x += wd + gap
        for w, x, wd, active in zip(ch, xs, widths, act):
            if active:
                kk = eo(prog(t, w["s"] - 0.03, 0.12))
                r = size * 0.45
                brush(c, [(x - 14 + r, CAP_Y + 3), (x - 14 + r + max(1, (wd + 28 - 2 * r) * kk), CAP_Y - 2)],
                      size * 1.1, YEL, seed=7, edge=None)
        for w, txt, x, wd, active in zip(ch, words, xs, widths, act):
            spoken = t >= w["s"] - 0.03
            sc = 1.0 + 0.08 * eob(prog(t, w["s"] - 0.03, 0.16)) * (1 if active else 0)
            ctext(c, txt, x + wd / 2, CAP_Y, size, INK if active else WHITE, "black", sc=sc,
                  stroke=0 if active else 14, stroke_col=INK, shadow=not active,
                  a=a_in * (1 if spoken else 0.8))
        c.restore()
        return


# ------------------------------------------------------------------ main
def draw_frame(c, frame):
    t = frame / FPS
    si = scene_index(t)
    draw_bg(c, t, si)
    dx, dy, z = camera(t)
    c.save()
    c.translate(CX + dx, CY + dy)
    c.scale(z, z)
    c.translate(-CX, -CY)
    t0, t1, fn = SCENES[si]
    fn(c, t)
    c.restore()
    draw_wipe(c, t)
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
    c.clear(skia.ColorBLACK)
    draw_frame(c, int(round(t * FPS)))
    surf.flushAndSubmit()
    Image.fromarray(buf[..., :3].copy()).save(path)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        for i in range(2, len(sys.argv) - 1, 2):
            still(float(sys.argv[i]), sys.argv[i + 1])
        return
    out_dir = os.path.join(REPO, "output")
    tmp = os.path.join(out_dir, "_parts")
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
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    os.path.join(out_dir, "_video_only.mp4")], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", os.path.join(out_dir, "_video_only.mp4"))


if __name__ == "__main__":
    main()
