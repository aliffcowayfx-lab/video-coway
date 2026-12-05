#!/usr/bin/env python3
"""Whiteboard ("lakaran") animation for the Coway Jom Tukar voiceover.

    python3 video/render.py                 -> output/_video_only.mp4 + output/_pen.json
    python3 video/render.py --still 8.0 f.png [--nohand]   (one frame, for checking / cover)

A hand with a marker draws every icon, writes every word and sketches the product photos
(outline first, then the colour fades in), timed to the words in captions.json.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import skia
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = os.path.join(os.path.dirname(ROOT), "video", "fonts")
W, H, FPS = 1080, 1920, 30
DUR = 41.0

PAPER = "#F3F2EE"
INK = "#222222"
BLUE = "#1F4E9A"
GREEN = "#2E7D4F"
RED = "#C62828"


def hx(h, a=1.0):
    h = h.lstrip("#")
    return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(255 * a))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


TF = {
    "hand": skia.Typeface.MakeFromFile(os.path.join(FONTS, "Kalam-Bold.ttf")),
    "cap": skia.Typeface.MakeFromFile(os.path.join(FONTS, "Poppins-Bold.ttf")),
}


def font(name, size):
    f = skia.Font(TF[name], size)
    f.setEdging(skia.Font.Edging.kAntiAlias)
    f.setSubpixel(True)
    return f


def stroke_paint(color, w, a=1.0):
    return skia.Paint(AntiAlias=True, Color=hx(color, a), Style=skia.Paint.kStroke_Style, StrokeWidth=w,
                      StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)


# ------------------------------------------------------------------ shape helpers (return polylines)
def line(p0, p1, n=24):
    return [(p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n) for i in range(n + 1)]


def arc(cx, cy, rx, ry, a0, a1, n=48):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        u = i / n
        v = 1 - u
        out.append((v ** 3 * p0[0] + 3 * v * v * u * p1[0] + 3 * v * u * u * p2[0] + u ** 3 * p3[0],
                    v ** 3 * p0[1] + 3 * v * v * u * p1[1] + 3 * v * u * u * p2[1] + u ** 3 * p3[1]))
    return out


def chain(*pts, n=16):
    out = []
    for a, b in zip(pts, pts[1:]):
        seg = line(a, b, n)
        out.extend(seg if not out else seg[1:])
    return out


def rect(x0, y0, x1, y1):
    return chain((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0 + 4, y0 - 3))


def rrect(x0, y0, x1, y1, r):
    pts = []
    for cx, cy, a0 in [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]:
        pts.extend(arc(cx, cy, r, r, a0, a0 + 90, 10))
    pts.append(pts[0])
    return pts


def arrow(p0, p1, head=28, curve=0.0):
    if curve:
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2 - curve
        shaft = bez(p0, (p0[0] * 0.4 + mx * 0.6, my), (p1[0] * 0.4 + mx * 0.6, my), p1)
        d = (p1[0] - shaft[-4][0], p1[1] - shaft[-4][1])
    else:
        shaft = line(p0, p1)
        d = (p1[0] - p0[0], p1[1] - p0[1])
    a = math.atan2(d[1], d[0])
    h1 = (p1[0] - head * math.cos(a - 0.5), p1[1] - head * math.sin(a - 0.5))
    h2 = (p1[0] - head * math.cos(a + 0.5), p1[1] - head * math.sin(a + 0.5))
    return [shaft, chain(h1, p1, h2, n=8)]


def person(cx, top, h, kind="man", mood="smile"):
    r = h * 0.11
    hy = top + r
    polys = [arc(cx, hy, r, r, -90, 275)]
    ex = r * 0.38
    polys += [line((cx - ex, hy - r * 0.15), (cx - ex, hy - r * 0.02), 3),
              line((cx + ex, hy - r * 0.15), (cx + ex, hy - r * 0.02), 3)]
    if mood == "smile":
        polys.append(arc(cx, hy + r * 0.2, r * 0.45, r * 0.38, 15, 165, 12))
    elif mood == "flat":
        polys.append(line((cx - r * 0.35, hy + r * 0.45), (cx + r * 0.35, hy + r * 0.4), 6))
    neck, hip = hy + r, top + h * 0.62
    if kind == "man":
        polys.append(arc(cx, hy, r * 1.08, r * 1.08, 195, 345, 16))           # hair
        polys.append(chain((cx - r * 0.18, neck + 4), (cx, neck + h * 0.16), (cx + r * 0.18, neck + 4), n=6))
    else:                                                                     # tudung
        polys.append(arc(cx, hy, r * 1.38, r * 1.38, 150, 390, 30))
        polys.append(chain((cx - r * 1.2, hy + r * 0.7), (cx, hy + r * 2.25), (cx + r * 1.2, hy + r * 0.7), n=8))
    polys.append(line((cx, neck), (cx, hip)))
    sh = neck + h * 0.07
    polys.append(chain((cx - h * 0.2, top + h * 0.47), (cx, sh), (cx + h * 0.2, top + h * 0.47)))
    polys.append(chain((cx - h * 0.14, top + h), (cx, hip), (cx + h * 0.14, top + h)))
    return polys


def house(cx, cy, s):
    return [chain((cx - 0.58 * s, cy - 0.02 * s), (cx, cy - 0.5 * s), (cx + 0.58 * s, cy - 0.02 * s)),
            chain((cx - 0.42 * s, cy - 0.12 * s), (cx - 0.42 * s, cy + 0.45 * s), (cx + 0.42 * s, cy + 0.45 * s),
                  (cx + 0.42 * s, cy - 0.12 * s)),
            chain((cx - 0.12 * s, cy + 0.45 * s), (cx - 0.12 * s, cy + 0.12 * s), (cx + 0.1 * s, cy + 0.12 * s),
                  (cx + 0.1 * s, cy + 0.45 * s), n=8),
            rect(cx + 0.2 * s, cy, cx + 0.34 * s, cy + 0.14 * s),
            line((cx + 0.27 * s, cy), (cx + 0.27 * s, cy + 0.14 * s), 6)]


def kitchen(x0, x1, y, sink_cx, sink_w):
    sw = sink_w
    return [line((x0, y), (x1, y), 40),
            chain((sink_cx - sw / 2, y), (sink_cx - sw * 0.44, y + sw * 0.32), (sink_cx + sw * 0.44, y + sw * 0.32),
                  (sink_cx + sw / 2, y)),
            chain((sink_cx + sw * 0.08, y), (sink_cx + sw * 0.08, y - sw * 0.42)) +
            arc(sink_cx - sw * 0.07, y - sw * 0.42, sw * 0.15, sw * 0.13, 0, -180, 14)[1:] +
            line((sink_cx - sw * 0.22, y - sw * 0.42), (sink_cx - sw * 0.22, y - sw * 0.3), 4)[1:],
            chain((x0, y), (x0, y + 220), (x1, y + 220), (x1, y)),
            line((sink_cx + sw * 0.85, y + 18), (sink_cx + sw * 0.85, y + 220), 10),
            line((x1 - 210, y + 18), (x1 - 210, y + 220), 10),
            line((sink_cx + sw * 0.85 + 30, y + 90), (sink_cx + sw * 0.85 + 30, y + 140), 4),
            line((x1 - 240, y + 90), (x1 - 240, y + 140), 4)]


def clock(cx, cy, r):
    return [arc(cx, cy, r, r, -90, 275, 40), chain((cx, cy - r * 0.6), (cx, cy), (cx + r * 0.45, cy + r * 0.15), n=6)]


def calendar(cx, cy, s):
    x0, y0, x1, y1 = cx - s / 2, cy - s * 0.42, cx + s / 2, cy + s * 0.45
    polys = [rrect(x0, y0, x1, y1, 14), line((x0, y0 + s * 0.22), (x1, y0 + s * 0.22)),
             line((cx - s * 0.22, y0 - 16), (cx - s * 0.22, y0 + 14), 4),
             line((cx + s * 0.22, y0 - 16), (cx + s * 0.22, y0 + 14), 4)]
    for i in range(3):
        for j in range(3):
            px, py = x0 + s * (0.22 + 0.28 * j), y0 + s * (0.38 + 0.18 * i)
            polys.append(line((px - 7, py), (px + 7, py), 3))
    return polys


def cart(cx, cy, s):
    return [chain((cx - 0.55 * s, cy - 0.42 * s), (cx - 0.4 * s, cy - 0.42 * s), (cx - 0.28 * s, cy + 0.12 * s),
                  (cx + 0.42 * s, cy + 0.12 * s), (cx + 0.52 * s, cy - 0.28 * s), (cx - 0.34 * s, cy - 0.28 * s)),
            line((cx - 0.28 * s, cy + 0.12 * s), (cx - 0.33 * s, cy + 0.25 * s), 6) +
            line((cx - 0.33 * s, cy + 0.25 * s), (cx + 0.42 * s, cy + 0.25 * s), 12)[1:],
            arc(cx - 0.2 * s, cy + 0.36 * s, 0.07 * s, 0.07 * s, 0, 360, 16),
            arc(cx + 0.32 * s, cy + 0.36 * s, 0.07 * s, 0.07 * s, 0, 360, 16)]


def heart(cx, cy, s):
    pts = []
    for i in range(61):
        t = math.pi * 2 * i / 60 + math.pi
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 34, cy - y * s / 34))
    return [pts]


def coins(cx, cy, s):
    polys = []
    for k in range(3):
        y = cy + s * 0.32 - k * s * 0.2
        polys.append(arc(cx, y, s * 0.42, s * 0.13, 0, 180, 18))
    top = cy + s * 0.32 - 2 * s * 0.2
    polys.append(arc(cx, top, s * 0.42, s * 0.13, 180, 362, 18))
    polys.append(line((cx - s * 0.42, top), (cx - s * 0.42, cy + s * 0.32), 8))
    polys.append(line((cx + s * 0.42, top), (cx + s * 0.42, cy + s * 0.32), 8))
    return polys


def binicon(cx, cy, s):
    return [line((cx - 0.42 * s, cy - 0.38 * s), (cx + 0.42 * s, cy - 0.38 * s)),
            chain((cx - 0.12 * s, cy - 0.38 * s), (cx - 0.12 * s, cy - 0.5 * s), (cx + 0.12 * s, cy - 0.5 * s),
                  (cx + 0.12 * s, cy - 0.38 * s), n=6),
            chain((cx - 0.34 * s, cy - 0.3 * s), (cx - 0.27 * s, cy + 0.5 * s), (cx + 0.27 * s, cy + 0.5 * s),
                  (cx + 0.34 * s, cy - 0.3 * s)),
            line((cx - 0.1 * s, cy - 0.18 * s), (cx - 0.08 * s, cy + 0.38 * s), 8),
            line((cx + 0.1 * s, cy - 0.18 * s), (cx + 0.08 * s, cy + 0.38 * s), 8)]


def cross(cx, cy, s):
    return [line((cx - s / 2, cy - s / 2), (cx + s / 2, cy + s / 2)),
            line((cx + s / 2, cy - s / 2), (cx - s / 2, cy + s / 2))]


def bubble(cx, cy, w, h, tail):
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    r = 30
    pts = arc(x0 + r, y0 + r, r, r, 180, 270, 8)
    pts += arc(x1 - r, y0 + r, r, r, 270, 360, 8)
    pts += arc(x1 - r, y1 - r, r, r, 0, 90, 8)
    pts += line((x1 - r, y1), (x0 + w * 0.3, y1), 12)
    pts += [tail]
    pts += line((x0 + w * 0.16, y1), (x0 + r, y1), 4)
    pts += arc(x0 + r, y1 - r, r, r, 90, 180, 8)
    pts.append(pts[0])
    return [pts]


def phone(cx, cy, h):
    w = h * 0.52
    return [rrect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, 26),
            line((cx - w * 0.15, cy - h / 2 + 22), (cx + w * 0.15, cy - h / 2 + 22), 6),
            arc(cx, cy + h / 2 - 26, 9, 9, 0, 360, 12)]


def wavy(x0, x1, y, amp=5, n=60):
    return [[(x0 + (x1 - x0) * i / n, y + amp * math.sin(i / n * math.pi * 5)) for i in range(n + 1)]]


def ellipse_mark(cx, cy, rx, ry):
    return [[(cx + rx * (1 + 0.04 * u) * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a)))
             for u, a in ((i / 70, -160 + 395 * i / 70) for i in range(71))]]


def sparks(cx, cy, r):
    out = []
    for a in (-150, -110, -70, -30):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        out.append(line((cx + ca * r, cy + sa * r), (cx + ca * r * 1.45, cy + sa * r * 1.45), 4))
    return out


# ------------------------------------------------------------------ drawable items
class Strokes:
    def __init__(self, polys, color, t0, t1, width=7.0, seed=0):
        rng = np.random.default_rng(seed + int(t0 * 100))
        self.t0, self.t1, self.color, self.width = t0, t1, color, width
        self.polys = []
        for poly in polys:
            ph, fr = rng.uniform(0, 6.3), rng.uniform(0.15, 0.3)
            pts = np.array(poly, float)
            k = np.arange(len(pts))
            pts[:, 0] += 1.3 * np.sin(k * fr + ph)
            pts[:, 1] += 1.3 * np.cos(k * fr * 1.3 + ph)
            seg = np.hypot(*np.diff(pts, axis=0).T) if len(pts) > 1 else np.zeros(0)
            self.polys.append((pts, np.concatenate([[0], np.cumsum(seg)])))
        self.total = sum(c[-1] for _, c in self.polys) or 1.0
        self.full = []
        for pts, _ in self.polys:
            p = skia.Path()
            p.moveTo(*pts[0])
            for x, y in pts[1:]:
                p.lineTo(x, y)
            self.full.append(p)

    def frac(self, t):
        return clamp((t - self.t0) / max(1e-6, self.t1 - self.t0))

    def _walk(self, d):
        for i, (pts, cum) in enumerate(self.polys):
            if d <= cum[-1] or i == len(self.polys) - 1:
                return i, min(d, cum[-1])
            d -= cum[-1]

    def draw(self, c, t):
        if t < self.t0:
            return
        f = self.frac(t)
        paint = stroke_paint(self.color, self.width)
        if f >= 1:
            for p in self.full:
                c.drawPath(p, paint)
            return
        idx, d = self._walk(f * self.total)
        for i in range(idx):
            c.drawPath(self.full[i], paint)
        pts, cum = self.polys[idx]
        j = int(np.searchsorted(cum, d))
        p = skia.Path()
        p.moveTo(*pts[0])
        for x, y in pts[1:j]:
            p.lineTo(x, y)
        if 0 < j < len(pts):
            u = (d - cum[j - 1]) / max(1e-6, cum[j] - cum[j - 1])
            p.lineTo(*(pts[j - 1] + (pts[j] - pts[j - 1]) * u))
        c.drawPath(p, paint)

    def pen(self, t):
        idx, d = self._walk(self.frac(t) * self.total)
        pts, cum = self.polys[idx]
        return tuple(np.array([np.interp(d, cum, pts[:, 0]), np.interp(d, cum, pts[:, 1])]))


class Write:
    """Handwritten text revealed left to right as the pen moves along it."""

    def __init__(self, s, x, y, size, color, t0, t1, maxw=960):
        self.s, self.color, self.t0, self.t1 = s, color, t0, t1
        self.font = font("hand", size)
        w = self.font.measureText(s)
        if w > maxw:
            self.font = font("hand", size * maxw / w)
            w = maxw
        self.size = self.font.getSize()
        self.w, self.x0, self.y = w, x - w / 2, y
        self.blob = skia.TextBlob.MakeFromString(s, self.font)

    def frac(self, t):
        return clamp((t - self.t0) / max(1e-6, self.t1 - self.t0))

    def draw(self, c, t):
        if t < self.t0:
            return
        f = self.frac(t)
        c.save()
        if f < 1:
            c.clipRect(skia.Rect(self.x0 - 20, self.y - self.size * 1.3, self.x0 + f * self.w, self.y + self.size * 0.6))
        c.drawTextBlob(self.blob, self.x0, self.y, skia.Paint(AntiAlias=True, Color=hx(self.color)))
        c.restore()

    def pen(self, t):
        f = self.frac(t)
        wig = math.sin(f * self.w / self.size * 9.0)
        return (self.x0 + f * self.w, self.y - self.size * 0.3 + wig * self.size * 0.22)


def cutout_old(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(float)[:174]
    bg = np.abs(a - a[2, 2]).sum(2) < 60
    lab, _ = ndimage.label(bg)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    alpha = (~np.isin(lab, list(edge))).astype(float)
    return np.dstack([a / 255, alpha])


def cutout_white(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(float)
    bg = a.min(2) > 243
    lab, _ = ndimage.label(bg)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    alpha = (~np.isin(lab, list(edge))).astype(float)
    alpha = ndimage.binary_opening(alpha > 0, iterations=1).astype(float)
    return np.dstack([a / 255, alpha])


def load_rgba(path):
    a = np.asarray(Image.open(path).convert("RGBA")).astype(float) / 255
    return a


def trim(rgba):
    ys, xs = np.where(rgba[..., 3] > 0.05)
    return rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def to_skia(rgba):
    a = np.clip(rgba * 255, 0, 255).astype(np.uint8)
    a[..., :3] = (a[..., :3].astype(float) * rgba[..., 3:4]).astype(np.uint8)   # premultiply
    return skia.Image.fromarray(np.ascontiguousarray(a), colorType=skia.kRGBA_8888_ColorType,
                                alphaType=skia.kPremul_AlphaType)


IMG_CACHE = {}


class Sketch:
    """Product photo: the pen hatches a pencil sketch row by row, then the colour fades in."""

    def __init__(self, name, cx, cy, h, t0, t1, tc, rows=5):
        self.t0, self.t1, self.tc, self.rows = t0, t1, tc, rows
        key = (name, int(h))
        if key not in IMG_CACHE:
            IMG_CACHE[key] = self.prepare(name, int(h))
        self.sketch, self.color, w = IMG_CACHE[key]
        self.w, self.h = w, int(h)
        self.x0, self.y0 = cx - w / 2, cy - h / 2

    @staticmethod
    def prepare(name, h):
        src = {"lama": lambda: cutout_old(os.path.join(ROOT, "assets", "penapis-air-lama.jpg")),
               "hitam": lambda: load_rgba(os.path.join(ROOT, "assets", "penapis-coway-hitam.png")),
               "putih": lambda: cutout_white(os.path.join(ROOT, "assets", "penapis-coway-putih.jpg"))}[name]()
        src = trim(src)
        w = int(round(src.shape[1] * h / src.shape[0]))
        im = Image.fromarray((src * 255).astype(np.uint8), "RGBA").resize((w, h), Image.LANCZOS)
        rgba = np.asarray(im).astype(float) / 255
        al = rgba[..., 3]
        lum = (rgba[..., :3] @ [0.3, 0.59, 0.11]) * al + (1 - al)
        lum = ndimage.gaussian_filter(lum, 1.2)
        mag = np.hypot(ndimage.sobel(lum, 0), ndimage.sobel(lum, 1))
        amag = np.hypot(*np.gradient(ndimage.gaussian_filter(al, 1.5)))
        lines = np.clip((mag - 0.12) / 0.5, 0, 1) * 0.85 + np.clip(amag * 6, 0, 1)
        # diagonal pencil hatching on the darker areas
        yy, xx = np.mgrid[0:h, 0:w]
        hatch = (np.sin((xx + yy) * 0.55) > 0.55).astype(float)
        shade = np.clip((0.92 - lum) * 0.5, 0, 0.4) * (0.35 + 0.65 * hatch) * al
        sa = np.clip(np.maximum(lines, shade), 0, 1)
        ink = np.dstack([np.full((h, w), 0.13), np.full((h, w), 0.13), np.full((h, w), 0.14), sa])
        return to_skia(ink), to_skia(rgba), w

    def _rowpos(self, t):
        f = clamp((t - self.t0) / max(1e-6, self.t1 - self.t0)) * self.rows
        k = min(self.rows - 1, int(f))
        u = f - k
        return k, u

    def draw(self, c, t):
        if t < self.t0:
            return
        rh = self.h / self.rows
        c.save()
        if t < self.t1:
            k, u = self._rowpos(t)
            clip = skia.Path()
            clip.addRect(skia.Rect(self.x0 - 4, self.y0 - 4, self.x0 + self.w + 4, self.y0 + k * rh))
            if k % 2 == 0:
                clip.addRect(skia.Rect(self.x0 - 4, self.y0 + k * rh - 1, self.x0 + u * self.w, self.y0 + (k + 1) * rh))
            else:
                clip.addRect(skia.Rect(self.x0 + (1 - u) * self.w, self.y0 + k * rh - 1, self.x0 + self.w + 4,
                                       self.y0 + (k + 1) * rh))
            c.clipPath(clip, doAntiAlias=True)
        c.drawImage(self.sketch, self.x0, self.y0)
        c.restore()
        ca = ease((t - self.t1) / max(1e-6, self.tc - self.t1))
        if ca > 0:
            c.drawImage(self.color, self.x0, self.y0, skia.SamplingOptions(),
                        skia.Paint(AntiAlias=True, Alphaf=ca))

    def pen(self, t):
        k, u = self._rowpos(t)
        rh = self.h / self.rows
        x = self.x0 + (u if k % 2 == 0 else 1 - u) * self.w
        y = self.y0 + (k + 0.5) * rh + math.sin(u * 40) * rh * 0.35
        return (x, y)


def S(polys, color, t0, t1, w=7.0):
    return Strokes(polys, color, t0, t1, w)


def T(s, x, y, size, color, t0, t1, maxw=960):
    return Write(s, x, y, size, color, t0, t1, maxw)


def box_around(wr, pad=22):
    x0, x1 = wr.x0 - pad, wr.x0 + wr.w + pad
    y0, y1 = wr.y - wr.size * 0.95, wr.y + wr.size * 0.3
    return [rect(x0, y0, x1, y1)]


def under(wr, gap=18):
    return wavy(wr.x0 - 6, wr.x0 + wr.w + 6, wr.y + gap, 4)


# ------------------------------------------------------------------ the storyboard (times = seconds in the voiceover)
def scenes():
    out = []

    # 1. "Penapis air lama tu jangan buang dulu."
    t1 = T("PENAPIS AIR LAMA", 540, 330, 104, BLUE, 0.02, 0.78)
    out.append((0.0, 3.38, [
        t1, S(under(t1), BLUE, 0.80, 0.98, 6),
        Sketch("lama", 540, 720, 560, 1.00, 1.66, 2.0),
        T("JANGAN BUANG DULU!", 540, 1200, 98, RED, 1.72, 2.60),
        S(binicon(880, 760, 170), INK, 2.62, 3.0),
        S(cross(880, 770, 190), RED, 3.0, 3.22, 9),
    ]))

    # 2. "Minggu lepas saya pergi rumah seorang pelanggan."
    out.append((3.38, 6.15, [
        T("MINGGU LEPAS...", 540, 420, 96, BLUE, 3.42, 4.06),
        S(person(250, 640, 340, "man"), INK, 4.08, 4.50),
        T("saya", 250, 1060, 58, BLUE, 4.50, 4.66),
        S(arrow((385, 810), (615, 810)), BLUE, 4.68, 4.86, 6),
        S(house(820, 800, 320), INK, 4.88, 5.45),
        T("rumah pelanggan", 820, 1060, 58, GREEN, 5.46, 6.02),
    ]))

    # 3. "Masuk dapur saya nampak penapis air brand lain dah lama terpasang kat sinki."
    t3 = T("DAPUR", 540, 270, 110, BLUE, 6.18, 6.60)
    out.append((6.15, 10.95, [
        t3, S(box_around(t3), BLUE, 6.62, 6.92, 6),
        S(kitchen(80, 1000, 860, 320, 300), INK, 6.94, 7.50),
        Sketch("lama", 790, 860 - 205, 410, 7.52, 8.20, 8.5),
        T("brand lain", 790, 420, 62, RED, 8.24, 8.70),
        S(clock(250, 1230, 66), INK, 9.0, 9.40),
        T("dah lama terpasang", 650, 1255, 68, GREEN, 9.44, 10.40, 700),
    ]))

    # 4. "Dia cakap air dia dah lain rasa. Filter pun saya dah tak ingat bila kali terakhir tukar."
    out.append((10.95, 16.85, [
        S(person(230, 420, 380, "woman", "flat"), INK, 11.0, 11.55),
        S(bubble(690, 470, 580, 250, (380, 520)), INK, 11.58, 12.05),
        T("“Air dah lain rasa...”", 690, 495, 60, RED, 12.08, 12.98, 520),
        S(calendar(270, 1050, 230), INK, 13.84, 14.45),
        T("?", 410, 950, 120, RED, 14.47, 14.68),
        T("bila kali terakhir", 710, 1010, 62, BLUE, 15.0, 15.70, 560),
        T("tukar filter?", 710, 1110, 74, RED, 15.72, 16.30, 560),
    ]))

    # 5. "Nak beli baru, sayang pula yang lama ni. Saya senyum."
    out.append((16.85, 20.70, [
        S(cart(290, 520, 240), INK, 16.90, 17.34),
        T("beli baru?", 290, 730, 66, GREEN, 17.36, 17.76),
        Sketch("lama", 780, 520, 330, 17.78, 18.25, 18.45),
        S(heart(940, 370, 100), RED, 18.28, 18.56),
        T("sayang yang lama", 780, 760, 60, RED, 18.60, 19.36, 520),
        S(person(330, 930, 330, "man"), INK, 19.62, 20.02),
        T("saya senyum", 720, 1110, 70, BLUE, 20.02, 20.62, 560),
    ]))

    # 6. "Kak, yang lama tu jangan buang. Dia boleh jimatkan duit akak."
    out.append((20.70, 25.00, [
        Sketch("lama", 540, 680, 420, 20.74, 21.28, 21.6),
        T("“Kak, yang lama tu...”", 540, 350, 74, BLUE, 21.30, 22.06),
        T("JANGAN BUANG!", 540, 1010, 112, RED, 22.08, 22.86),
        S(coins(330, 1205, 150), INK, 23.24, 23.70),
        T("RM", 330, 1155, 40, GREEN, 23.70, 23.78),
        T("JIMAT DUIT!", 680, 1240, 92, GREEN, 23.80, 24.46, 560),
        S(sparks(330, 1200, 80), GREEN, 24.48, 24.70, 6),
    ]))

    # 7. "Dia pandang saya. Pelik."
    out.append((25.00, 27.10, [
        S(person(330, 560, 380, "woman", "flat"), INK, 25.04, 25.55),
        S(person(760, 560, 380, "man"), INK, 25.58, 26.06),
        T("?", 450, 560, 130, RED, 26.10, 26.30),
        T("PELIK...", 540, 1150, 124, RED, 26.32, 26.96),
    ]))

    # 8. "Sekarang Coway ada promo Jom Tukar. Bawa penapis air brand lain, akak dapat 3 bulan tambahan,
    #     bayar RM20 sebulan sahaja."
    jom = T("JOM TUKAR!", 540, 360, 134, BLUE, 28.62, 29.32)
    rm = T("RM20 / bulan", 540, 1245, 112, RED, 33.30, 34.10)
    out.append((27.10, 35.68, [
        T("PROMO COWAY", 540, 200, 74, GREEN, 27.14, 28.04),
        jom, S(box_around(jom, 26), BLUE, 29.34, 29.62, 6),
        Sketch("lama", 250, 700, 360, 29.66, 30.30, 30.6),
        T("brand lain", 250, 945, 58, RED, 30.55, 31.04),
        S(arrow((420, 650), (610, 650), 30, curve=60), BLUE, 31.06, 31.30, 7),
        Sketch("hitam", 800, 690, 440, 31.32, 32.04, 32.4),
        T("+3 BULAN TAMBAHAN", 540, 1075, 78, GREEN, 32.08, 33.0),
        rm, S(ellipse_mark(540, 1210, rm.w / 2 + 60, 95), RED, 34.14, 34.62, 7),
    ]))

    # 9. "DM saya atau tekan link kat bio. Saya Aliff Syafiq."
    name = T("Aliff Syafiq", 540, 1255, 104, BLUE, 38.44, 39.24)
    out.append((35.68, DUR + 1, [
        T("DM SAYA", 540, 270, 112, BLUE, 35.72, 36.30),
        S(phone(250, 560, 300), INK, 36.32, 36.70),
        T("DM", 250, 580, 64, BLUE, 36.70, 36.86),
        T("tekan link di bio", 680, 580, 66, GREEN, 36.88, 37.58, 520),
        Sketch("putih", 540, 935, 380, 37.62, 38.38, 38.7),
        name, S(under(name, 24), BLUE, 39.27, 39.56, 6),
    ]))
    return out


SCENES = scenes()
ITEMS = sorted([it for _, _, items in SCENES for it in items], key=lambda i: i.t0)
OFF = (1300.0, 2300.0)


def pen_at(t):
    """Pen tip position and whether it is touching the board."""
    for it in ITEMS:
        if it.t0 <= t <= it.t1:
            return it.pen(t), True
    prev = [i for i in ITEMS if i.t1 < t]
    nxt = [i for i in ITEMS if i.t0 > t]
    prev = prev[-1] if prev else None
    nxt = nxt[0] if nxt else None
    if prev and nxt and nxt.t0 - prev.t1 < 1.5:
        a, b = prev.pen(prev.t1), nxt.pen(nxt.t0)
        u = ease((t - prev.t1) / (nxt.t0 - prev.t1))
        lift = math.sin(math.pi * u) * min(60, 30 + math.hypot(b[0] - a[0], b[1] - a[1]) * 0.08)
        return (a[0] + (b[0] - a[0]) * u + lift * 0.5, a[1] + (b[1] - a[1]) * u - lift), False
    if prev and t - prev.t1 < 0.5:
        a = prev.pen(prev.t1)
        u = ease((t - prev.t1) / 0.5)
        return (a[0] + (OFF[0] - a[0]) * u, a[1] + (OFF[1] - a[1]) * u), False
    if nxt and nxt.t0 - t < 0.5:
        b = nxt.pen(nxt.t0)
        u = ease(1 - (nxt.t0 - t) / 0.5)
        return (OFF[0] + (b[0] - OFF[0]) * u, OFF[1] + (b[1] - OFF[1]) * u), False
    return OFF, False


# ------------------------------------------------------------------ hand, paper, captions
HAND = skia.Image.open(os.path.join(HERE, "hand.png"))
HAND_TIP = json.load(open(os.path.join(HERE, "hand.json")))["tip"]


def make_shadow():
    a = np.asarray(Image.open(os.path.join(HERE, "hand.png")))[..., 3]
    sh = Image.fromarray(a).filter(ImageFilter.GaussianBlur(14))
    arr = np.zeros((a.shape[0], a.shape[1], 4), np.uint8)
    arr[..., 3] = (np.asarray(sh) * 0.22).astype(np.uint8)
    return skia.Image.fromarray(arr, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)


HAND_SHADOW = make_shadow()


def draw_hand(c, pos, down):
    x, y = pos
    rot = (x - 540) / 540 * 4 - (y - 960) / 960 * 3
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    off = 16 if down else 34
    c.drawImage(HAND_SHADOW, -HAND_TIP[0] + off, -HAND_TIP[1] + off * 1.3)
    c.drawImage(HAND, -HAND_TIP[0], -HAND_TIP[1])
    c.restore()


def make_paper():
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot((xx - W / 2) / W, (yy - H * 0.45) / H)
    base = np.array([243, 242, 238], float)
    shade = 1 - 0.07 * np.clip(r - 0.2, 0, 1) ** 1.4
    noise = ndimage.gaussian_filter(rng.standard_normal((H, W)), 1.0) * 1.6
    img = base[None, None, :] * shade[..., None] + noise[..., None]
    a = np.dstack([np.clip(img, 0, 255), np.full((H, W), 255)]).astype(np.uint8)
    return skia.Image.fromarray(a, colorType=skia.kRGBA_8888_ColorType)


PAPER_IMG = make_paper()

WORDS = json.load(open(os.path.join(HERE, "captions.json")))


def build_chunks():
    chunks, cur = [], []
    for w in WORDS:
        cur.append(w)
        text = " ".join(x["w"] for x in cur)
        if len(cur) >= 4 or len(text) > 22 or w["w"][-1] in ".,?!":
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    out = []
    for i, ch in enumerate(chunks):
        start = ch[0]["s"] - 0.08
        end = chunks[i + 1][0]["s"] - 0.08 if i + 1 < len(chunks) else DUR
        end = min(end, ch[-1]["e"] + 0.9) if i + 1 < len(chunks) else end
        out.append((start, end, ch))
    return out


CHUNKS = build_chunks()
CAP_Y = 1470


def draw_captions(c, t):
    for start, end, ch in CHUNKS:
        if not (start <= t < end):
            continue
        f = font("cap", 48)
        space = f.measureText(" ")
        widths = [f.measureText(w["w"]) for w in ch]
        total = sum(widths) + space * (len(ch) - 1)
        pad, hh = 30, 84
        k = ease((t - start) / 0.12)
        c.save()
        c.translate(540, CAP_Y)
        c.scale(0.92 + 0.08 * k, 0.92 + 0.08 * k)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(-total / 2 - pad, -hh / 2, total / 2 + pad, hh / 2), 20, 20),
                    skia.Paint(AntiAlias=True, Color=hx("#DCE6F3", 0.96 * k)))
        x = -total / 2
        for w, wd in zip(ch, widths):
            said = t >= w["s"] - 0.02
            colr = hx("#173A78", k) if said else hx("#7F8DA8", k)
            c.drawString(w["w"], x, 16, f, skia.Paint(AntiAlias=True, Color=colr))
            x += wd + space
        c.restore()


# ------------------------------------------------------------------ frame
def render_frame(c, t, hand=True):
    c.drawImage(PAPER_IMG, 0, 0)
    for s0, s1, items in SCENES:
        if not (s0 <= t < s1):
            continue
        fade = 1 - ease((t - (s1 - 0.18)) / 0.18)
        if fade < 1:
            c.saveLayerAlpha(None, int(255 * fade))
        for it in items:
            it.draw(c, t)
        if fade < 1:
            c.restore()
    pos, down = pen_at(t)
    draw_captions(c, t)
    if hand:
        draw_hand(c, pos, down)
    return pos, down


def main():
    if len(sys.argv) >= 4 and sys.argv[1] == "--still":
        surf = skia.Surface(W, H)
        render_frame(surf.getCanvas(), float(sys.argv[2]), hand="--nohand" not in sys.argv)
        surf.makeImageSnapshot().save(sys.argv[3], skia.kPNG)
        return
    out_dir = os.path.join(ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)
    n = int(DUR * FPS)
    # Skia's native surface is BGRA on this platform: tell ffmpeg the real byte order
    pix = "bgra" if skia.Surface(1, 1).imageInfo().colorType() == skia.kBGRA_8888_ColorType else "rgba"
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix,
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "14", "-pix_fmt", "yuv420p", os.path.join(out_dir, "_video_only.mp4")],
                          stdin=subprocess.PIPE)
    surf = skia.Surface(W, H)
    track = []
    for i in range(n):
        t = i / FPS
        pos, down = render_frame(surf.getCanvas(), t)
        track.append([round(pos[0], 1), round(pos[1], 1), int(down)])
        ff.stdin.write(surf.makeImageSnapshot().tobytes())
        if i % 150 == 0:
            print(f"  frame {i}/{n}", flush=True)
    ff.stdin.close()
    ff.wait()
    json.dump({"fps": FPS, "pen": track}, open(os.path.join(out_dir, "_pen.json"), "w"))
    print("video -> output/_video_only.mp4")


if __name__ == "__main__":
    main()
