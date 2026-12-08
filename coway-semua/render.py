#!/usr/bin/env python3
"""Comic / paint-collage animation for the Coway "semua produk" voiceover.

    python3 render.py                    -> build/_video_only.mp4  (1080x1920, 30 fps)
    python3 render.py --still 20.5 a.png -> one frame, for checking

Look: cream paper, paint splats, halftone dots, brush strokes and comic bursts, with
fast cuts timed to the words. Graphics move "on twos" (15 steps a second) and boil
slightly between steps, like hand-drawn animation; products get a printed
sticker edge and red/cyan misregistration.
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
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
W, H, FPS = 1080, 1920, 30
DUR = 60.6
NFRAMES = int(round(DUR * FPS))
CX = W / 2
STAGE_Y = 760          # vertical centre of the main action

# ------------------------------------------------------------------ colours
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def col(h, a=1.0):
    r, g, b = hx(h)
    return skia.Color(r, g, b, int(255 * max(0.0, min(1.0, a))))


INK, PAPER, WHITE = "#1C1A22", "#E9DCC6", "#FFFDF6"
YEL, PINK, CYAN, RED, BLUE, GREEN, BROWN = ("#FFD319", "#FF3D9A", "#22D1CC", "#EF3B3B", "#2F5BEA",
                                            "#3BC46B", "#8A6438")


# ------------------------------------------------------------------ maths
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, t0, d):
    return clamp((t - t0) / d) if d > 0 else float(t >= t0)


def eo(x):
    return 1 - (1 - x) ** 3


def eob(x, s=2.2):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def popin(t, t0, d=0.2):
    """0 -> 1 with overshoot."""
    if t < t0:
        return 0.0
    return eob(prog(t, t0, d))


def slam(t, t0, d=0.2, big=1.9):
    """Scale that crashes down from `big` to 1 with a small bounce."""
    if t < t0:
        return 0.0
    p = prog(t, t0, d)
    if p < 1:
        return big - (big - 1) * eo(p) + 0.0
    k = t - t0 - d
    return 1 + 0.06 * math.sin(k * 30) * math.exp(-k * 9)


def decay(t, t0, k=8.0):
    return math.exp(-(t - t0) * k) if t >= t0 else 0.0


def q2(t):
    """Time quantised to 15 steps/s: animation 'on twos'."""
    return math.floor(t * 15 + 1e-6) / 15


def step(t):
    return int(math.floor(t * 15 + 1e-6))


def jit(t, seed, amp=3.0):
    r = np.random.default_rng((step(t) * 7919 + seed * 104729) & 0xFFFFFFFF)
    return r.uniform(-amp, amp), r.uniform(-amp, amp)


# ------------------------------------------------------------------ fonts & paints
TF = {k: skia.Typeface.MakeFromFile(os.path.join(HERE, "fonts", v)) for k, v in {
    "bang": "Bangers-Regular.ttf", "mark": "PermanentMarker-Regular.ttf",
    "anton": "Anton-Regular.ttf", "pop": "Poppins-Black.ttf"}.items()}
_fc = {}


def font(name, size):
    key = (name, round(size, 1))
    if key not in _fc:
        f = skia.Font(TF[name], key[1])
        f.setEdging(skia.Font.Edging.kAntiAlias)
        f.setSubpixel(True)
        _fc[key] = f
    return _fc[key]


def P(c_, a=1.0, stroke=0, cap=True, blur=0):
    p = skia.Paint(AntiAlias=True, Color=col(c_, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap:
            p.setStrokeCap(skia.Paint.kRound_Cap)
            p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


def sk_img(arr):
    return skia.Image.fromarray(np.ascontiguousarray(arr), colorType=skia.kRGBA_8888_ColorType,
                                alphaType=skia.kUnpremul_AlphaType)


# ------------------------------------------------------------------ textures (built once)
def make_paper():
    rng = np.random.default_rng(3)
    w, h = W + 60, H + 60
    base = np.array(hx(PAPER), np.float32)
    lo = ndimage.gaussian_filter(rng.standard_normal((h // 8 + 1, w // 8 + 1)), 6)
    lo = ndimage.zoom(lo / (np.abs(lo).max() + 1e-9), 8, order=1)[:h, :w]
    mid = ndimage.gaussian_filter(rng.standard_normal((h, w)), 1.6)
    mid /= np.abs(mid).max()
    fine = rng.standard_normal((h, w)) * 0.5
    lum = lo * 7 + mid * 9 + fine * 4
    img = np.clip(base[None, None, :] + lum[..., None], 0, 255).astype(np.uint8)
    im = Image.fromarray(img).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(900):        # paper fibres
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        a = rng.uniform(0, math.pi)
        L = rng.uniform(4, 18)
        v = int(rng.choice([150, 250]))
        d.line([(x, y), (x + L * math.cos(a), y + L * math.sin(a))], fill=(v - 40, v - 50, v - 70, 26), width=1)
    for _ in range(90):         # tiny specks
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        r = rng.uniform(0.6, 1.8)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(70, 60, 50, 110))
    yy, xx = np.mgrid[0:h, 0:w]
    vig = 1 - 0.08 * (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    arr = np.asarray(im).astype(np.float32)
    arr[..., :3] *= vig[..., None]
    return sk_img(np.clip(arr, 0, 255).astype(np.uint8))


def make_grain():
    rng = np.random.default_rng(11)
    out = []
    for _ in range(4):
        n = ndimage.gaussian_filter(rng.standard_normal((H // 2, W // 2)), 0.6)
        n = np.clip(128 + n * 120, 0, 255).astype(np.uint8)
        out.append(sk_img(np.stack([n, n, n, np.full_like(n, 255)], -1)))
    return out


def make_paint_tex():
    """Grey texture multiplied over paint fills: dry-brush streaks and pigment mottling."""
    rng = np.random.default_rng(5)
    n = 512
    a = ndimage.gaussian_filter(rng.standard_normal((n, n)), (1.0, 14))   # streaks
    b = ndimage.gaussian_filter(rng.standard_normal((n, n)), 5)
    v = a / np.abs(a).max() * 0.6 + b / np.abs(b).max() * 0.4
    v = np.clip(225 + v * 45, 120, 255).astype(np.uint8)
    return sk_img(np.stack([v, v, v, np.full_like(v, 255)], -1))


PAPER_IMG = make_paper()
GRAIN = make_grain()
PAINT_TEX = make_paint_tex()
PAINT_SHADER = PAINT_TEX.makeShader(skia.TileMode.kRepeat, skia.TileMode.kRepeat, SAMP)


# ------------------------------------------------------------------ products
PRODUCTS = ["penapis-air", "penapis-udara", "massage-chair", "peti-sejuk",
            "washer-dryer", "aircond", "set-tilam", "outdoor-filter"]
PAD = 26


def load_product(name):
    im = Image.open(os.path.join(BUILD, name + ".png")).convert("RGBA")
    a = np.asarray(im).copy()
    full = np.zeros((a.shape[0] + 2 * PAD, a.shape[1] + 2 * PAD, 4), np.uint8)
    full[PAD:-PAD, PAD:-PAD] = a
    alpha = full[..., 3] > 60
    yy, xx = np.mgrid[-PAD:PAD + 1, -PAD:PAD + 1]

    def dil(r):
        m = ndimage.binary_dilation(alpha, structure=(xx ** 2 + yy ** 2 <= r * r)[PAD - r:PAD + r + 1,
                                                                                    PAD - r:PAD + r + 1])
        m = ndimage.gaussian_filter(m.astype(np.float32), 0.8)
        return (np.clip(m, 0, 1) * 255).astype(np.uint8)

    def solid(mask, c_):
        r, g, b = hx(c_)
        o = np.zeros_like(full)
        o[..., 0], o[..., 1], o[..., 2], o[..., 3] = r, g, b, mask
        return sk_img(o)

    return {"img": sk_img(full), "white": solid(dil(13), WHITE), "ink": solid(dil(19), INK),
            "w": full.shape[1], "h": full.shape[0]}


PROD = {n: load_product(n) for n in PRODUCTS}
LABEL = {"penapis-air": "PENAPIS AIR", "penapis-udara": "PENAPIS UDARA", "massage-chair": "MASSAGE CHAIR",
         "peti-sejuk": "PETI AIS", "washer-dryer": "WASHER DRYER", "aircond": "AIRCOND",
         "set-tilam": "SET TILAM", "outdoor-filter": "OUTDOOR FILTER"}


def tint(c_):
    p = skia.Paint(AntiAlias=True)
    p.setColorFilter(skia.ColorFilters.Blend(col(c_), skia.BlendMode.kSrcIn))
    return p


def draw_product(c, name, x, y, box_w, box_h, t, rot=0.0, scale=1.0, alpha=1.0, seed=0, chroma=1.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    pr = PROD[name]
    s = min(box_w / (pr["w"] - 2 * PAD), box_h / (pr["h"] - 2 * PAD)) * scale
    jx, jy = jit(t, seed + 1, 2.0)
    c.save()
    c.translate(x + jx, y + jy)
    c.rotate(rot + jit(t, seed + 2, 0.6)[0])
    c.scale(s, s)
    ox, oy = -pr["w"] / 2, -pr["h"] / 2
    if alpha < 0.99:
        c.saveLayerAlpha(None, int(alpha * 255))
    sx, sy = jit(t, seed + 3, 5)
    c.drawImage(pr["ink"], ox + 6 / s * 0 + sx, oy + sy + 4, SAMP, None)
    c.drawImage(pr["white"], ox, oy, SAMP, None)
    if chroma > 0:
        d = 9 / s * chroma
        pp = tint(PINK)
        pp.setAlphaf(0.75)
        c.drawImage(pr["img"], ox - d, oy + d * 0.4, SAMP, pp)
        pc = tint(CYAN)
        pc.setAlphaf(0.75)
        c.drawImage(pr["img"], ox + d, oy - d * 0.4, SAMP, pc)
    c.drawImage(pr["img"], ox, oy, SAMP, None)
    if alpha < 0.99:
        c.restore()
    c.restore()


# ------------------------------------------------------------------ paint primitives
def smooth_closed(pts):
    path = skia.Path()
    n = len(pts)
    mids = [((pts[i][0] + pts[(i + 1) % n][0]) / 2, (pts[i][1] + pts[(i + 1) % n][1]) / 2) for i in range(n)]
    path.moveTo(*mids[-1])
    for i in range(n):
        path.quadTo(pts[i][0], pts[i][1], mids[i][0], mids[i][1])
    path.close()
    return path


@lru_cache(maxsize=256)
def splat_shape(seed, spikes=7):
    rng = np.random.default_rng(seed)
    n = 70
    th = np.linspace(0, 2 * math.pi, n, endpoint=False)
    rr = np.ones(n)
    for k in range(2, 8):
        rr += rng.uniform(0.02, 0.1) / (k * 0.5) * np.sin(k * th + rng.uniform(0, 6.3))
    for _ in range(spikes):
        a0 = rng.uniform(0, 2 * math.pi)
        wdt = rng.uniform(0.05, 0.12)
        dd = np.angle(np.exp(1j * (th - a0)))
        rr += rng.uniform(0.25, 0.75) * np.exp(-(dd / wdt) ** 2)
    pts = [(math.cos(a) * r, math.sin(a) * r) for a, r in zip(th, rr)]
    drops = []
    for _ in range(int(rng.integers(14, 26))):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(1.05, 1.9)
        drops.append((math.cos(a) * d, math.sin(a) * d, rng.uniform(0.015, 0.07) * (2.1 - d)))
    return smooth_closed(pts), tuple(drops)


def paint_fill(c, path, c_, alpha=1.0, tex=True):
    c.drawPath(path, P(c_, alpha))
    if tex:
        p = skia.Paint(AntiAlias=True)
        p.setShader(PAINT_SHADER)
        p.setBlendMode(skia.BlendMode.kMultiply)
        p.setAlphaf(0.7 * alpha)
        c.drawPath(path, p)


def splat(c, x, y, r, c_, t, t0=None, seed=1, rot=0.0, alpha=1.0, grow=0.18):
    """Paint splat that bursts open at t0."""
    k = 1.0 if t0 is None else popin(q2(t), t0, grow)
    if k <= 0.01:
        return
    path, drops = splat_shape(seed)
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(r * k, r * k)
    paint_fill(c, path, c_, alpha)
    dp = skia.Path()
    for dx, dy, dr in drops:
        dp.addCircle(dx, dy, dr)
    paint_fill(c, dp, c_, alpha, tex=False)
    c.restore()


def halftone(c, x, y, rx, ry, c_, t=0, t0=None, spacing=20, ang=22, seed=2, off=INK, alpha=1.0):
    k = 1.0 if t0 is None else eo(prog(q2(t), t0, 0.2))
    if k <= 0.01:
        return
    rng = np.random.default_rng(seed)
    path, path2 = skia.Path(), skia.Path()
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    R = max(rx, ry) * 1.3
    nrm = rng.uniform(0.75, 1.0, 4000)
    i = 0
    for gy in np.arange(-R, R, spacing):
        for gx in np.arange(-R, R, spacing):
            px, py = gx * ca - gy * sa, gx * sa + gy * ca
            d = math.hypot(px / (rx * k), py / (ry * k))
            i += 1
            if d >= 1:
                continue
            r = spacing * 0.48 * (1 - d) ** 0.6 * nrm[i % 4000]
            if r < 1.2:
                continue
            path.addCircle(x + px, y + py, r)
            path2.addCircle(x + px + spacing * 0.22, y + py + spacing * 0.18, r * 0.55)
    if off:
        c.drawPath(path2, P(off, 0.85 * alpha))
    c.drawPath(path, P(c_, alpha))


def curve(pts):
    """Catmull-Rom through pts -> skia.Path."""
    path = skia.Path()
    path.moveTo(*pts[0])
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        path.cubicTo(*c1, *c2, *p2)
    return path


def partial(path, f):
    if f >= 0.999:
        return path
    m = skia.PathMeasure(path, False)
    out = skia.Path()
    L = m.getLength()
    m.getSegment(0, L * max(0.0, f), out, True)
    return out


def brush(c, pts, width, c_, t=0, t0=None, d=0.25, seed=3, arrow=False, under=None, alpha=1.0):
    """Dry-brush stroke along pts, drawn on over d seconds from t0."""
    f = 1.0 if t0 is None else eo(prog(q2(t), t0, d))
    if f <= 0.01:
        return
    full = curve(pts)
    path = partial(full, f)
    rng = np.random.default_rng(seed)
    if under:
        c.save()
        c.translate(width * 0.18, width * 0.22)
        c.drawPath(path, P(under, alpha, stroke=width * 0.9))
        c.restore()
    c.drawPath(path, P(c_, alpha, stroke=width))
    for _ in range(7):     # ragged dry-brush edges
        o = rng.uniform(-0.62, 0.62) * width
        c.save()
        c.translate(o * 0.7, o)
        p = P(c_, alpha * rng.uniform(0.5, 0.9), stroke=rng.uniform(0.06, 0.16) * width)
        p.setPathEffect(skia.DashPathEffect.Make([rng.uniform(20, 90), rng.uniform(4, 30)], rng.uniform(0, 50)))
        c.drawPath(path, p)
        c.restore()
    if arrow and f > 0.97:
        m = skia.PathMeasure(full, False)
        pos, tan = m.getPosTan(m.getLength())
        ax, ay, tx, ty = pos.x(), pos.y(), tan.x(), tan.y()
        nx, ny = -ty, tx
        s = width * 1.5
        ap = skia.Path()
        ap.moveTo(ax + tx * s * 1.1, ay + ty * s * 1.1)
        ap.lineTo(ax + nx * s - tx * s * 0.3, ay + ny * s - ty * s * 0.3)
        ap.lineTo(ax - nx * s - tx * s * 0.3, ay - ny * s - ty * s * 0.3)
        ap.close()
        if under:
            c.save()
            c.translate(width * 0.18, width * 0.22)
            c.drawPath(ap, P(under, alpha))
            c.restore()
        paint_fill(c, ap, c_, alpha)


@lru_cache(maxsize=128)
def burst_shape(seed, n=14):
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(2 * n):
        a = i / (2 * n) * 2 * math.pi + rng.uniform(-0.05, 0.05)
        r = rng.uniform(0.88, 1.12) if i % 2 == 0 else rng.uniform(0.55, 0.68)
        pts.append((math.cos(a) * r, math.sin(a) * r))
    path = skia.Path()
    path.moveTo(*pts[0])
    for p in pts[1:]:
        path.lineTo(*p)
    path.close()
    return path


def burst(c, x, y, r, t, t0=None, seed=4, fill=YEL, edge=CYAN, rot=0.0, sx=1.15):
    k = 1.0 if t0 is None else popin(q2(t), t0, 0.16)
    if k <= 0.01:
        return
    path = burst_shape(seed)
    c.save()
    c.translate(x, y)
    c.rotate(rot + jit(t, seed, 1.2)[0])
    c.scale(r * k * sx, r * k)
    c.save()
    c.translate(0.04, 0.05)
    c.drawPath(path, P(PINK, 0.9))
    c.restore()
    paint_fill(c, path, fill)
    if edge:
        c.drawPath(path, P(edge, 1, stroke=0.07))
    c.restore()


def speed_lines(c, x, y, ang, length, n, c_, t, seed=5, width=6, spread=180, alpha=1.0):
    rng = np.random.default_rng(seed * 31 + step(t))
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    for _ in range(n):
        o = rng.uniform(-spread, spread)
        L = length * rng.uniform(0.4, 1.0)
        st = rng.uniform(0, length * 0.5)
        px, py = x - sa * o, y + ca * o
        c.drawLine(px - ca * st, py - sa * st, px - ca * (st + L), py - sa * (st + L),
                   P(c_, alpha * rng.uniform(0.5, 1), stroke=width * rng.uniform(0.4, 1.2)))


def radial_lines(c, x, y, r0, r1, n, c_, t, seed=6, width=5, alpha=1.0):
    rng = np.random.default_rng(seed * 17 + step(t))
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi)
        a0 = r0 * rng.uniform(1, 1.4)
        c.drawLine(x + math.cos(a) * a0, y + math.sin(a) * a0, x + math.cos(a) * r1, y + math.sin(a) * r1,
                   P(c_, alpha, stroke=width * rng.uniform(0.4, 1.4)))


def sparkle(c, x, y, r, c_, t, t0=None, rot=0.0):
    k = 1.0 if t0 is None else popin(q2(t), t0, 0.15) * (0.7 + 0.3 * math.sin(step(t) * 1.7 + x))
    if k <= 0.01:
        return
    r *= k
    p = skia.Path()
    for i in range(8):
        a = math.radians(rot) + i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.28
        (p.moveTo if i == 0 else p.lineTo)(x + math.cos(a) * rr, y + math.sin(a) * rr)
    p.close()
    c.drawPath(p, P(INK, 1, stroke=5))
    c.drawPath(p, P(c_))


# ------------------------------------------------------------------ text
def text(c, s, x, y, size, fill=WHITE, fnt="bang", t=0, t0=None, rot=0.0, scale=1.0, maxw=980,
         outline=INK, ow=None, shadow=PINK, cyan=CYAN, seed=0, mode="slam", alpha=1.0, align="c"):
    """Comic lettering: ink outline + misregistered pink/cyan copies, boiling on twos."""
    if t0 is not None:
        if t < t0:
            return
        k = slam(q2(t), t0, 0.16, 1.7) if mode == "slam" else popin(q2(t), t0, 0.18)
        scale *= k
    if scale <= 0.01:
        return
    lines = s.split("\n")
    f = font(fnt, size)
    wmax = max(f.measureText(ln) for ln in lines)
    fit = min(1.0, maxw / max(1, wmax))
    lh = size * (0.95 if fnt == "bang" else 1.1)
    m = f.getMetrics()
    base = -(m.fAscent + m.fDescent) / 2
    jx, jy = jit(t, seed + 9, 2.2)
    c.save()
    c.translate(x + jx, y + jy)
    c.rotate(rot + jit(t, seed + 10, 0.7)[0])
    c.scale(scale * fit, scale * fit)
    if alpha < 0.99:
        c.saveLayerAlpha(None, int(alpha * 255))
    ow = size * 0.13 if ow is None else ow
    for i, ln in enumerate(lines):
        w = f.measureText(ln)
        ox = -w / 2 if align == "c" else 0
        oy = base + (i - (len(lines) - 1) / 2) * lh
        if shadow:
            c.drawString(ln, ox + size * 0.07, oy + size * 0.08, f, P(shadow, 1, stroke=ow))
            c.drawString(ln, ox + size * 0.07, oy + size * 0.08, f, P(shadow))
        if cyan:
            c.drawString(ln, ox - size * 0.04, oy - size * 0.03, f, P(cyan, 0.9))
        if outline:
            c.drawString(ln, ox, oy, f, P(outline, 1, stroke=ow))
        c.drawString(ln, ox, oy, f, P(fill))
    if alpha < 0.99:
        c.restore()
    c.restore()


def mtext(c, s, x, y, size, fill=INK, t=0, t0=None, rot=-3.0, **kw):
    """Hand-written marker caption (no outline, slight pink offset)."""
    kw.setdefault("shadow", None)
    kw.setdefault("cyan", None)
    kw.setdefault("outline", None)
    kw.setdefault("mode", "pop")
    text(c, s, x, y, size, fill=fill, fnt="mark", t=t, t0=t0, rot=rot, **kw)


def tape(c, x, y, w, h, c_=WHITE, rot=-2.0, seed=8, alpha=1.0):
    rng = np.random.default_rng(seed)
    p = skia.Path()
    n = 16
    pts = []
    for i in range(n + 1):
        pts.append((-w / 2 + w * i / n, -h / 2 + rng.uniform(-3, 3)))
    for i in range(6):
        pts.append((w / 2 + rng.uniform(-6, 6), -h / 2 + h * (i + 1) / 6))
    for i in range(n, -1, -1):
        pts.append((-w / 2 + w * i / n, h / 2 + rng.uniform(-3, 3)))
    for i in range(5, 0, -1):
        pts.append((-w / 2 + rng.uniform(-6, 6), -h / 2 + h * i / 6))
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    p.close()
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.save()
    c.translate(6, 8)
    c.drawPath(p, P("#000000", 0.18 * alpha, blur=6))
    c.restore()
    paint_fill(c, p, c_, alpha * 0.96)
    c.restore()


def label(c, s, x, y, t, t0, size=74, c_=YEL, rot=-2.5, seed=8, fg=INK):
    k = popin(q2(t), t0, 0.16)
    if k <= 0.01:
        return
    f = font("bang", size)
    w = f.measureText(s) + size * 0.9
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    tape(c, 0, 0, w, size * 1.25, c_, rot, seed)
    text(c, s, 0, 4, size, fill=fg, t=t, rot=rot, outline=None, shadow=None, cyan=None, seed=seed)
    c.restore()


def stamp(c, s, x, y, size, t, t0, c_=RED, rot=-10, seed=12):
    """Rubber stamp that thumps down at t0."""
    if t < t0:
        return
    k = slam(q2(t), t0, 0.12, 2.4)
    f = font("bang", size)
    w = f.measureText(s) + size * 0.8
    h = size * 1.35
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(k, k)
    r = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), 18, 18)
    c.drawRRect(r, P(WHITE, 0.55))
    c.drawRRect(r, P(c_, 1, stroke=size * 0.11))
    m = f.getMetrics()
    c.drawString(s, -f.measureText(s) / 2, -(m.fAscent + m.fDescent) / 2, f, P(c_))
    # worn ink: knock out a few specks
    rng = np.random.default_rng(seed)
    sp = skia.Path()
    for _ in range(40):
        sp.addCircle(rng.uniform(-w / 2, w / 2), rng.uniform(-h / 2, h / 2), rng.uniform(1.5, 5))
    c.drawPath(sp, P(WHITE, 0.6))
    c.restore()


# ------------------------------------------------------------------ little drawings
def ink_poly(c, pts, fill, width=9, closed=True):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if closed:
        p.close()
        paint_fill(c, p, fill)
    c.drawPath(p, P(INK, 1, stroke=width))


def drop_path(x, y, s):
    p = skia.Path()
    p.moveTo(x, y - s * 1.35)
    p.cubicTo(x + s * 0.35, y - s * 0.8, x + s, y - s * 0.25, x + s, y + s * 0.25)
    p.cubicTo(x + s, y + s * 0.82, x + s * 0.55, y + s, x, y + s)
    p.cubicTo(x - s * 0.55, y + s, x - s, y + s * 0.82, x - s, y + s * 0.25)
    p.cubicTo(x - s, y - s * 0.25, x - s * 0.35, y - s * 0.8, x, y - s * 1.35)
    p.close()
    return p


def drop(c, x, y, s, c_, specks=False, seed=0):
    p = drop_path(x, y, s)
    paint_fill(c, p, c_)
    if specks:
        rng = np.random.default_rng(seed)
        sp = skia.Path()
        for _ in range(int(s / 3)):
            a, d = rng.uniform(0, 6.3), rng.uniform(0, 0.8) * s
            sp.addCircle(x + math.cos(a) * d, y + 0.2 * s + math.sin(a) * d * 0.8, rng.uniform(2, s * 0.08))
        c.drawPath(sp, P("#4A3420", 0.9))
    c.drawPath(p, P(INK, 1, stroke=max(4, s * 0.06)))
    c.drawPath(skia.Path().addArc(skia.Rect.MakeXYWH(x - s * 0.6, y - s * 0.2, s * 0.8, s * 0.9), 160, 70),
               P(WHITE, 0.85, stroke=s * 0.09))


def cloud_path(x, y, s, seed=0, n=7):
    rng = np.random.default_rng(seed)
    p = skia.Path()
    for i in range(n):
        a = math.pi + i / (n - 1) * math.pi
        r = s * rng.uniform(0.32, 0.45)
        p.addCircle(x + math.cos(a) * s * 0.75, y + math.sin(a) * s * 0.4, r)
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - s * 1.05, y - s * 0.15, s * 2.1, s * 0.55),
                                     s * 0.27, s * 0.27))
    return p.makeAsWinding() if hasattr(p, "makeAsWinding") else p


def cloud(c, x, y, s, fill, seed=0, outline=True):
    p = skia.Path()
    rng = np.random.default_rng(seed)
    blobs = [(-0.7, 0.1, 0.42), (-0.3, -0.25, 0.5), (0.25, -0.3, 0.55), (0.72, 0.05, 0.42), (0.0, 0.18, 0.5),
             (-0.45, 0.25, 0.38), (0.45, 0.25, 0.4)]
    for bx, by, br in blobs:
        p.addCircle(x + bx * s, y + by * s, br * s * rng.uniform(0.9, 1.1))
    if outline:
        c.drawPath(p, P(INK, 1, stroke=s * 0.08))
    paint_fill(c, p, fill)


def coin(c, x, y, r, rot=0):
    c.save()
    c.translate(x, y)
    c.scale(max(0.15, abs(math.cos(math.radians(rot)))), 1)
    c.drawCircle(0, 0, r, P(INK))
    c.drawCircle(0, 0, r * 0.86, P(YEL))
    c.drawCircle(0, 0, r * 0.62, P("#E0A800", 1, stroke=r * 0.08))
    f = font("bang", r * 0.8)
    c.drawString("RM", -f.measureText("RM") / 2, r * 0.28, f, P("#B07F00"))
    c.restore()


def heart(c, x, y, s, c_):
    p = skia.Path()
    p.moveTo(x, y + s * 0.9)
    p.cubicTo(x - s * 1.6, y - s * 0.2, x - s * 0.7, y - s * 1.3, x, y - s * 0.45)
    p.cubicTo(x + s * 0.7, y - s * 1.3, x + s * 1.6, y - s * 0.2, x, y + s * 0.9)
    p.close()
    c.drawPath(p, P(INK, 1, stroke=s * 0.18))
    paint_fill(c, p, c_)


def check(c, x, y, s, t, t0, c_=GREEN):
    brush(c, [(x - s, y), (x - s * 0.35, y + s * 0.6), (x + s * 1.1, y - s * 0.9)], s * 0.38, c_, t, t0, 0.2,
          under=INK)


def cross(c, x, y, s, t, t0, c_=RED):
    brush(c, [(x - s, y - s), (x + s, y + s)], s * 0.3, c_, t, t0, 0.12, under=INK, seed=21)
    brush(c, [(x + s, y - s), (x - s, y + s)], s * 0.3, c_, t, t0 + 0.13, 0.12, under=INK, seed=22)


def zzz(c, x, y, s, t, t0):
    for i, (dx, dy, k) in enumerate([(0, 0, 1), (s * 0.8, -s * 0.9, 0.75), (s * 1.4, -s * 1.7, 0.55)]):
        if t >= t0 + i * 0.2:
            text(c, "Z", x + dx, y + dy + math.sin(t * 3 + i) * 8, s * k, fill=BLUE, t=t, t0=t0 + i * 0.2,
                 seed=40 + i, mode="pop", rot=-12)


def house(c, x, y, s, c_=INK, f=1.0, width=14):
    pts = [(x - s, y + s * 0.8), (x - s, y - s * 0.15), (x, y - s), (x + s, y - s * 0.15), (x + s, y + s * 0.8),
           (x - s, y + s * 0.8)]
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    c.drawPath(partial(p, f), P(c_, 1, stroke=width))


def zigzag(c, x, y, s, ang, t, seed=0, c_=RED):
    j = jit(t, seed, 4)
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    pts = []
    for i in range(5):
        u = i / 4 * s
        v = (s * 0.18) * (1 if i % 2 else -1)
        pts.append((x + ca * u - sa * v + j[0], y + sa * u + ca * v + j[1]))
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    c.drawPath(p, P(INK, 1, stroke=s * 0.16))
    c.drawPath(p, P(c_, 1, stroke=s * 0.09))


def battery(c, x, y, s, lvl, c_):
    ink = P(INK, 1, stroke=s * 0.07)
    r = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - s, y - s * 0.5, s * 2, s), s * 0.12, s * 0.12)
    c.drawRRect(r, P(WHITE))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - s * 0.88, y - s * 0.38, s * 1.76 * lvl, s * 0.76),
                                      s * 0.06, s * 0.06), P(c_))
    c.drawRRect(r, ink)
    c.drawRect(skia.Rect.MakeXYWH(x + s, y - s * 0.2, s * 0.15, s * 0.4), P(INK))


def clock(c, x, y, r, t, speed=8.0):
    c.drawCircle(x + 8, y + 10, r, P(PINK))
    c.drawCircle(x, y, r, P(WHITE))
    c.drawCircle(x, y, r, P(INK, 1, stroke=r * 0.09))
    for i in range(12):
        a = i / 12 * 2 * math.pi
        c.drawLine(x + math.cos(a) * r * 0.78, y + math.sin(a) * r * 0.78, x + math.cos(a) * r * 0.9,
                   y + math.sin(a) * r * 0.9, P(INK, 1, stroke=r * 0.05))
    tq = q2(t)
    a1 = tq * speed - math.pi / 2
    a2 = tq * speed / 12 - math.pi / 2
    c.drawLine(x, y, x + math.cos(a2) * r * 0.45, y + math.sin(a2) * r * 0.45, P(INK, 1, stroke=r * 0.09))
    c.drawLine(x, y, x + math.cos(a1) * r * 0.72, y + math.sin(a1) * r * 0.72, P(RED, 1, stroke=r * 0.06))
    c.drawCircle(x, y, r * 0.07, P(INK))


def calendar(c, x, y, s, t, t0, txt="BULAN NI"):
    k = popin(q2(t), t0, 0.18)
    if k <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.rotate(6)
    c.scale(k, k)
    c.drawRect(skia.Rect.MakeXYWH(-s + 10, -s * 0.8 + 12, s * 2, s * 1.7), P(INK, 0.9))
    c.drawRect(skia.Rect.MakeXYWH(-s, -s * 0.8, s * 2, s * 1.7), P(WHITE))
    paint_fill(c, skia.Path().addRect(skia.Rect.MakeXYWH(-s, -s * 0.8, s * 2, s * 0.42)), RED)
    c.drawRect(skia.Rect.MakeXYWH(-s, -s * 0.8, s * 2, s * 1.7), P(INK, 1, stroke=8))
    f = font("bang", s * 0.3)
    c.drawString(txt, -f.measureText(txt) / 2, -s * 0.48, f, P(WHITE))
    for i in range(4):
        c.drawCircle(-s * 0.6 + i * s * 0.4, -s * 0.8, s * 0.06, P(INK))
    for r in range(4):
        for k2 in range(6):
            c.drawRect(skia.Rect.MakeXYWH(-s * 0.85 + k2 * s * 0.29, -s * 0.25 + r * s * 0.26, s * 0.2, s * 0.17),
                       P(INK, 0.25))
    c.restore()


def chat_bubble(c, x, y, w, h, t, t0, c_=WHITE):
    k = popin(q2(t), t0, 0.18)
    if k <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    p = skia.Path()
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), h * 0.3, h * 0.3))
    tail = skia.Path()
    tail.moveTo(-w * 0.25, h / 2 - 10)
    tail.lineTo(-w * 0.38, h / 2 + h * 0.35)
    tail.lineTo(-w * 0.05, h / 2 - 10)
    tail.close()
    c.save()
    c.translate(12, 14)
    c.drawPath(p, P(PINK))
    c.drawPath(tail, P(PINK))
    c.restore()
    c.drawPath(p, P(INK, 1, stroke=14))
    c.drawPath(tail, P(INK, 1, stroke=14))
    c.drawPath(p, P(c_))
    c.drawPath(tail, P(c_))
    c.restore()


# ------------------------------------------------------------------ scenes
# each: fn(c, t, lt) where lt = t - scene start. Words land on the voiceover's word times.

def s_hook(c, t, lt):
    halftone(c, 820, 420, 260, 200, CYAN, t, 0.0, seed=1)
    splat(c, 520, 800, 330, PINK, t, 0.0, seed=11, rot=10)
    brush(c, [(140, 1130), (420, 1080), (760, 1110), (960, 1040)], 40, YEL, t, 0.1, 0.3, under=PINK, arrow=True)
    mtext(c, "KORANG", 380, 560, 92, t=t, t0=0.0, rot=-6)
    text(c, "PERNAH\nTAK?", 540, 820, 230, fill=WHITE, t=t, t0=0.18, rot=-4, seed=1)
    text(c, "?", 900, 560, 260, fill=YEL, t=t, t0=0.3, rot=14, seed=2)


def s_penat(c, t, lt):
    T = 1.54
    if t < T:
        halftone(c, 300, 1000, 280, 200, PINK, t, 0.98, seed=3)
        brush(c, [(120, 520), (520, 470), (960, 520)], 34, CYAN, t, 0.98, 0.25, under=INK, seed=4)
        mtext(c, "BALIK KERJA...", 540, 560, 100, t=t, t0=0.98)
        battery(c, 540, 860, 190, max(0.08, 0.7 - (t - 0.98) * 1.1), YEL if t < 1.3 else RED)
        return
    halftone(c, 820, 1080, 260, 220, CYAN, t, T, seed=5)
    burst(c, 540, 800, 470, t, T, seed=7)
    battery(c, 220, 470, 110, 0.08, RED) if step(t) % 4 < 3 else None
    text(c, "PENAT\nGILA!", 540, 800, 250, fill=RED, t=t, t0=T, rot=-5, seed=3)
    for i, (dx, dy) in enumerate([(-380, -260), (390, -300), (420, 300)]):
        if t > T + 0.1:
            drop(c, 540 + dx + (t - T) * dx * 0.3, 800 + dy + (t - T) * 120, 34, CYAN)


def s_lenguh(c, t, lt):
    splat(c, 540, 800, 360, CYAN, t, 2.96, seed=13, rot=-30)
    halftone(c, 250, 470, 220, 170, PINK, t, 2.96, seed=6)
    mtext(c, "BADAN", 360, 560, 110, t=t, t0=2.96)
    text(c, "LENGUH!", 540, 820, 230, fill=YEL, t=t, t0=3.28, rot=-3, seed=5)
    if t > 3.3:
        for i, (x, y, a) in enumerate([(130, 660, -30), (860, 600, 200), (900, 980, 150), (170, 1020, 20),
                                       (520, 1080, 80)]):
            zigzag(c, x, y, 110, a, t, seed=i)


def s_habuk(c, t, lt):
    halftone(c, 540, 820, 440, 330, "#8D8579", t, 4.0, seed=8, spacing=24, off=None, alpha=0.8)
    hx_, hy = 540, 860
    brush(c, [(hx_ - 300, hy + 230), (hx_ - 300, hy - 40), (hx_, hy - 300), (hx_ + 300, hy - 40),
              (hx_ + 300, hy + 230)], 26, INK, t, 4.0, 0.35, seed=9)
    mtext(c, "RUMAH PULA...", 540, 450, 100, t=t, t0=4.0)
    if t >= 4.64:
        for i, (dx, dy, s) in enumerate([(-260, 140, 150), (240, 200, 170), (0, 40, 190), (-80, 300, 140),
                                         (300, -40, 120)]):
            k = popin(q2(t), 4.64 + i * 0.05, 0.2)
            if k > 0:
                cloud(c, hx_ + dx + (t - 4.64) * (dx * 0.25), hy + dy - (t - 4.64) * 30, s * k, "#B4ACA0", seed=i,
                      outline=False)
        rng = np.random.default_rng(step(t))
        for _ in range(40):
            c.drawCircle(rng.uniform(150, 930), rng.uniform(500, 1250), rng.uniform(2, 7), P("#6E665B", 0.8))
    text(c, "BERHABUK?!", 540, 1180, 170, fill=WHITE, t=t, t0=4.64, rot=-4, seed=6)


def s_fikir(c, t, lt):
    halftone(c, 300, 1200, 260, 180, CYAN, t, 5.6, seed=9)
    for i, (x, y, r) in enumerate([(250, 1220, 26), (320, 1130, 40), (400, 1030, 56)]):
        if t >= 5.6 + i * 0.07:
            c.drawCircle(x, y, r, P(INK, 1, stroke=10))
            c.drawCircle(x, y, r, P(WHITE))
    k = popin(q2(t), 5.75, 0.22)
    if k > 0:
        c.save()
        c.translate(560, 720)
        c.scale(k, k)
        cloud(c, 0, 0, 430, WHITE, seed=3)
        c.restore()
    mtext(c, "TERFIKIR...", 560, 480, 80, t=t, t0=5.84, rot=-4, fill=PINK)
    if t >= 6.74:
        mtext(c, "BILALAH AKU NAK", 560, 575, 70, t=t, t0=6.74, rot=-2)
    if t >= 7.64:
        brush(c, [(300, 830), (560, 815), (830, 830)], 80, YEL, t, 7.86, 0.2, seed=10)
        text(c, "HIDUP\nSELESA", 560, 770, 140, fill=CYAN, t=t, t0=7.64, rot=-3, seed=7)
    text(c, "SIKIT?", 620, 985, 110, fill=PINK, t=t, t0=8.24, rot=4, seed=8)
    for i, (x, y) in enumerate([(130, 420), (950, 520), (930, 1150)]):
        text(c, "?", x, y + math.sin(t * 4 + i) * 10, 140, fill=[PINK, YEL, CYAN][i], t=t, t0=5.7 + 0.2 * i,
             rot=-15 + 15 * i, seed=20 + i, mode="pop")


def s_dulu(c, t, lt):
    halftone(c, 540, 780, 420, 380, "#C9A27A", t, 9.14, seed=10, off=None, alpha=0.7)
    ang = np.linspace(-0.2, 4.3, 14)
    pts = [(540 + math.cos(-a) * 330, 780 + math.sin(-a) * 330) for a in ang]
    brush(c, pts, 44, PINK, t, 9.14, 0.4, arrow=True, under=INK, seed=11)
    text(c, "DULU...", 540, 740, 200, fill=YEL, t=t, t0=9.14, rot=-4, seed=9)
    mtext(c, "SAYA PUN\nMACAM TU", 540, 920, 84, t=t, t0=9.52, rot=-3)


def s_keruh(c, t, lt):
    splat(c, 540, 800, 320, "#C9A27A", t, 10.98, seed=15)
    mtext(c, "AIR PAIP", 540, 440, 110, t=t, t0=10.98)
    k = slam(q2(t), 11.0, 0.18, 1.5)
    if k > 0:
        c.save()
        c.translate(540, 820)
        c.scale(k, k)
        c.rotate(math.sin(q2(t) * 6) * 4)
        drop(c, 0, 0, 220, BROWN, specks=True, seed=3)
        c.restore()
    text(c, "KERUH!", 540, 1150, 190, fill=YEL, t=t, t0=11.44, rot=-5, seed=10)
    cross(c, 820, 560, 90, t, 11.5)


def s_berat(c, t, lt):
    for i, (x, y, s) in enumerate([(300, 680, 260), (760, 640, 230), (540, 800, 300)]):
        k = popin(q2(t), 12.26 + i * 0.06, 0.25)
        if k > 0:
            cloud(c, x + math.sin(t + i) * 12, y, s * k, "#9A938A", seed=10 + i)
    mtext(c, "UDARA DALAM RUMAH", 540, 340, 76, t=t, t0=12.26, fill=INK)
    T = 13.22
    if t >= T - 0.2:
        yy = 380 + 640 * eo(prog(q2(t), T - 0.2, 0.2))
        ink_poly(c, [(400, yy - 110), (680, yy - 110), (760, yy + 110), (320, yy + 110)], INK, 10)
        f = font("bang", 120)
        c.drawString("10 KG", 540 - f.measureText("10 KG") / 2, yy + 50, f, P(WHITE))
    text(c, "RASA BERAT!", 540, 1250, 170, fill=WHITE, t=t, t0=T, rot=-3, seed=11)
    if t >= T:
        speed_lines(c, 540, 1000, 0, 1, 1, INK, t)
        radial_lines(c, 540, 1130, 260, 420, 14, INK, t, seed=3, width=7, alpha=decay(t, T, 4))


def s_tilam_bad(c, t, lt):
    halftone(c, 540, 900, 420, 260, PINK, t, 14.14, seed=12)
    mtext(c, "TILAM PULA...", 540, 470, 100, t=t, t0=14.14)
    k = popin(q2(t), 14.2, 0.2)
    if k > 0:
        c.save()
        c.translate(540, 860)
        c.scale(k, k)
        sag = 40 + 10 * math.sin(q2(t) * 8)
        p = skia.Path()
        p.moveTo(-380, -60)
        p.quadTo(0, -60 + sag * 2, 380, -60)
        p.lineTo(380, 90)
        p.quadTo(0, 90 + sag * 2, -380, 90)
        p.close()
        c.drawPath(p, P(INK, 1, stroke=14))
        paint_fill(c, p, "#9FB4F0")
        for i in range(5):     # broken springs poking out
            x = -280 + i * 140
            yb = -60 + sag * 2 * (1 - (x / 380) ** 2) - 10
            pts = [(x, yb)]
            for j in range(1, 6):
                pts.append((x + (18 if j % 2 else -18), yb - j * 22 - (i % 2) * 10))
            pp = skia.Path()
            pp.moveTo(*pts[0])
            for q in pts[1:]:
                pp.lineTo(*q)
            c.drawPath(pp, P(INK, 1, stroke=7))
        c.restore()
    text(c, "DAH TAK\nSELESA!", 540, 1150, 160, fill=YEL, t=t, t0=14.88, rot=-4, seed=12)


def s_upgrade(c, t, lt):
    halftone(c, 540, 820, 380, 420, CYAN, t, 15.8, seed=13)
    brush(c, [(540, 1180), (520, 900), (560, 600), (540, 420)], 90, YEL, t, 15.8, 0.3, arrow=True, under=PINK,
          seed=12)
    mtext(c, "NAK UPGRADE", 540, 760, 110, t=t, t0=15.9, rot=-6)
    text(c, "SEMUA?", 540, 930, 190, fill=WHITE, t=t, t0=16.3, rot=-3, seed=13)


def s_mahal(c, t, lt):
    T = 17.14
    splat(c, 540, 820, 380, RED, t, 16.98, seed=17, rot=40)
    rng = np.random.default_rng(5)
    for i in range(14):
        x = rng.uniform(80, 1000)
        y = (rng.uniform(-400, 1800) + (q2(t) - 16.98) * 900) % 1900
        text(c, rng.choice(["RM", "$"]), x, y, rng.uniform(60, 110), fill=YEL, t=t, rot=rng.uniform(-30, 30),
             seed=60 + i, shadow=None, mode="pop")
    mtext(c, "RASA...", 300, 470, 110, t=t, t0=16.98)
    text(c, "MAHAL\nSANGAT!", 540, 830, 230, fill=WHITE, t=t, t0=T, rot=-6, seed=14)
    stamp(c, "RM$$$$", 760, 1180, 90, t, 17.6, rot=-12)


def s_tapi(c, t, lt):
    k = prog(t, 18.36, 1.88)
    radial_lines(c, 540, 820, 330 - 150 * k, 1300, int(20 + 60 * k), INK, t, seed=4, width=5 + 6 * k)
    halftone(c, 540, 820, 300 + 200 * k, 300 + 200 * k, YEL, t, 18.36, seed=14, off=None, alpha=0.6)
    text(c, "TAPI...", 540, 640, 210, fill=WHITE, t=t, t0=18.36, rot=-5, seed=15)
    mtext(c, "SATU HARI,", 540, 850, 110, t=t, t0=18.78, rot=-3)
    text(c, "SAYA JUMPA...", 540, 1020, 140, fill=YEL, t=t, t0=19.76, rot=-2, seed=16)


def s_coway(c, t, lt):
    T = 20.24
    for i, (x, y, r, c_) in enumerate([(160, 420, 170, PINK), (930, 460, 150, CYAN), (180, 1170, 160, CYAN),
                                       (920, 1150, 190, PINK), (540, 380, 120, YEL)]):
        splat(c, x, y, r, c_, t, T + 0.03 * i, seed=30 + i, rot=i * 40)
    radial_lines(c, 540, 800, 380, 1200, 40, INK, t, seed=7, width=8)
    burst(c, 540, 800, 520, t, T, seed=9, fill=YEL, edge=CYAN)
    text(c, "COWAY!", 540, 790, 260, fill=BLUE, t=t, t0=T, rot=-6, seed=17, ow=34, shadow=WHITE)
    mtext(c, "jumpa", 330, 560, 80, t=t, t0=T, rot=-12, fill=INK)


PARADE = [  # (t0, product, motif, doodle)
    (21.10, "penapis-air", "splatY", "drops"),
    (22.06, "penapis-udara", "halfC", "wind"),
    (23.16, "massage-chair", "burst", "ahh"),
    (24.08, "peti-sejuk", "splatP", "snow"),
    (24.98, "washer-dryer", "brush", "bubbles"),
    (25.90, "aircond", "halfP", "cold"),
    (26.58, "set-tilam", "splatC", "zzz"),
    (27.40, "outdoor-filter", "burst2", "house"),
]


def s_parade(i):
    t0, name, motif, doodle = PARADE[i]

    def fn(c, t, lt):
        side = [-1, 1, 0, 1, -1, 0, 1, -1][i]
        rot0 = [-6, 5, -4, 6, -5, 3, -3, 4][i]
        if motif == "splatY":
            splat(c, 540, 800, 400, YEL, t, t0, seed=40 + i)
        elif motif == "halfC":
            halftone(c, 540, 780, 420, 460, CYAN, t, t0, seed=40 + i)
            brush(c, [(120, 1100), (500, 1000), (980, 1060)], 60, PINK, t, t0, 0.2, under=INK, seed=40 + i)
        elif motif in ("burst", "burst2"):
            burst(c, 540, 800, 500, t, t0, seed=40 + i, fill=YEL if motif == "burst" else CYAN,
                  edge=CYAN if motif == "burst" else YEL)
        elif motif == "splatP":
            splat(c, 540, 800, 400, PINK, t, t0, seed=40 + i, rot=70)
        elif motif == "brush":
            brush(c, [(80, 1150), (400, 900), (700, 650), (1000, 420)], 150, YEL, t, t0, 0.18, under=PINK,
                  arrow=False, seed=40 + i)
        elif motif == "halfP":
            halftone(c, 540, 800, 460, 340, PINK, t, t0, seed=40 + i)
        elif motif == "splatC":
            splat(c, 540, 820, 420, CYAN, t, t0, seed=40 + i, rot=-20)
        if doodle == "house":
            house(c, 540, 860, 400, INK, eo(prog(q2(t), t0 + 0.1, 0.3)), 16)
        # product slams in
        p = eo(prog(q2(t), t0, 0.14))
        x = 540 + side * (1 - p) * 900
        y = 780 - (1 - p) * (700 if side == 0 else 0)
        if p < 1:
            speed_lines(c, x, y, 0 if side else 90, 600, 14, INK, t, seed=i, spread=260)
        drift = (t - t0) * 0.04
        wide = name in ("aircond", "set-tilam")
        draw_product(c, name, x, y, 900 if wide else 640, 560 if wide else 760, t, rot=rot0 * (1 - drift),
                     scale=1 + drift, seed=i * 10)
        # doodles
        tt = q2(t)
        if doodle == "drops":
            for k_, (dx, dy) in enumerate([(-330, -250), (320, -200), (-300, 230)]):
                if t > t0 + 0.12 + 0.06 * k_:
                    drop(c, 540 + dx, 780 + dy + math.sin(tt * 5 + k_) * 12, 48, CYAN)
        elif doodle == "wind":
            for k_ in range(3):
                pts = [(140 + j * 60, 520 + k_ * 120 + math.sin(j * 0.9 + tt * 6 + k_) * 24) for j in range(5)]
                brush(c, pts, 14, WHITE, t, t0 + 0.1 + k_ * 0.06, 0.2, under=INK, seed=70 + k_)
        elif doodle == "ahh":
            text(c, "AHH~", 820, 470, 120, fill=PINK, t=t, t0=t0 + 0.2, rot=12, seed=70, mode="pop")
            for k_ in range(3):
                heart(c, 220 + k_ * 50, 520 - k_ * 70 - (tt - t0) * 60, 30 + k_ * 6, PINK) if t > t0 + 0.15 else None
        elif doodle == "snow":
            for k_, (dx, dy) in enumerate([(-320, -280), (330, -200), (340, 260), (-330, 220)]):
                sparkle(c, 540 + dx, 780 + dy, 46, WHITE, t, t0 + 0.1 + k_ * 0.05, rot=tt * 60)
        elif doodle == "bubbles":
            for k_ in range(7):
                bx = [150, 230, 120, 880, 960, 850, 930][k_]
                by = 1150 - ((tt - t0) * 500 + k_ * 90) % 700
                c.drawCircle(bx, by, 18 + (k_ % 3) * 10, P(INK, 1, stroke=6))
                c.drawCircle(bx, by, 18 + (k_ % 3) * 10, P(WHITE, 0.6))
        elif doodle == "cold":
            for k_ in range(4):
                pts = [(300 + k_ * 160 + math.sin(j + tt * 7) * 20, 950 + j * 60) for j in range(5)]
                brush(c, pts, 16, CYAN, t, t0 + 0.12 + k_ * 0.04, 0.2, under=INK, seed=80 + k_)
            sparkle(c, 200, 520, 44, WHITE, t, t0 + 0.15, rot=tt * 60)
            sparkle(c, 880, 560, 36, WHITE, t, t0 + 0.2, rot=-tt * 60)
        elif doodle == "zzz":
            zzz(c, 800, 500, 110, t, t0 + 0.15)
        elif doodle == "house":
            text(c, "PUN ADA!", 540, 1060, 150, fill=PINK, t=t, t0=28.58, rot=-5, seed=71)
            mtext(c, "SAMPAI...", 620, 330, 90, t=t, t0=t0)
        # name tag + counter
        label(c, LABEL[name], 540, 1230, t, t0 + 0.08, size=84, c_=[YEL, WHITE, PINK, CYAN][i % 4], seed=90 + i)
        text(c, f"{i + 1:02d}", 150, 330, 96, fill=WHITE, t=t, t0=t0, rot=-8, seed=95 + i, mode="pop")
    return fn


GRID = [(190, 610, -8), (440, 570, 5), (690, 610, -4), (920, 580, 7),
        (180, 940, 6), (430, 960, -6), (680, 940, 5), (920, 970, -7)]


def s_semua(c, t, lt):
    T = 28.9
    halftone(c, 540, 820, 480, 420, YEL, t, T, seed=20, off=None, alpha=0.8)
    for i, name in enumerate(PRODUCTS):
        x, y, r = GRID[i]
        k = popin(q2(t), T + 0.07 * i, 0.18)
        draw_product(c, name, x, y, 230, 290, t, rot=r, scale=k, seed=200 + i, chroma=0.6)
    mtext(c, "SEMUA DALAM", 540, 360, 110, t=t, t0=29.78, rot=-4)
    T2 = 30.46
    if t >= T2:
        burst(c, 540, 1250, 290, t, T2, seed=21, fill=PINK, edge=YEL, sx=1.7)
    text(c, "1 JENAMA!", 540, 1250, 170, fill=WHITE, t=t, t0=T2, rot=-4, seed=21)


def s_bersih(c, t, lt):
    T = 31.2
    splat(c, 760, 760, 300, CYAN, t, T, seed=50)
    draw_product(c, "penapis-air", 330, 800, 430, 620, t, rot=-5, scale=slam(q2(t), T, 0.16, 1.4), seed=300)
    k = popin(q2(t), 31.9, 0.2)
    if k > 0:
        c.save()
        c.translate(780, 760)
        c.scale(k, k)
        drop(c, 0, 0, 170, "#7FD8FF")
        c.restore()
        for j, (dx, dy) in enumerate([(-170, -200), (170, -170), (190, 170)]):
            sparkle(c, 780 + dx, 760 + dy, 50, WHITE, t, 32.24 + 0.05 * j, rot=q2(t) * 40)
    mtext(c, "SEKARANG", 300, 400, 90, t=t, t0=T)
    text(c, "AIR MINUM\nBERSIH!", 540, 1220, 160, fill=WHITE, t=t, t0=31.76, rot=-4, seed=22)
    check(c, 930, 1060, 55, t, 32.4)


def s_segar(c, t, lt):
    T = 33.0
    halftone(c, 540, 780, 460, 420, CYAN, t, T, seed=51)
    for k_ in range(4):
        pts = [(80 + j * 110, 500 + k_ * 170 + math.sin(j * 0.8 + q2(t) * 6 + k_) * 40) for j in range(10)]
        brush(c, pts, 16, WHITE, t, T + k_ * 0.04, 0.25, under=INK, seed=100 + k_)
    draw_product(c, "penapis-udara", 540, 790, 380, 700, t, rot=4, scale=slam(q2(t), T, 0.16, 1.4), seed=310)
    text(c, "UDARA\nSEGAR!", 540, 1220, 170, fill=YEL, t=t, t0=33.2, rot=-4, seed=23)


def s_urut(c, t, lt):
    T = 33.96
    burst(c, 540, 800, 480, t, 35.46, seed=52, fill=PINK, edge=YEL)
    splat(c, 540, 820, 380, YEL, t, T, seed=53) if t < 35.46 else None
    vib = 4 * math.sin(q2(t) * 60) if t > 35.46 else 0
    draw_product(c, "massage-chair", 540 + vib, 840, 600, 600, t, rot=-3, scale=slam(q2(t), T, 0.16, 1.3),
                 seed=320)
    mtext(c, "BALIK KERJA", 540, 330, 96, t=t, t0=T)
    mtext(c, "TERUS DUDUK...", 540, 430, 86, t=t, t0=34.76, fill=PINK)
    if t > 35.46:
        for k_, (hx0, hy0) in enumerate([(150, 760), (930, 700), (190, 1010), (900, 1000)]):
            heart(c, hx0, hy0 - (q2(t) - 35.46) * 90, 36, RED)
        for side in (-1, 1):
            for j in range(3):
                r = 330 + j * 40
                c.drawArc(skia.Rect.MakeXYWH(540 - r, 800 - r, 2 * r, 2 * r), 180 - 20 if side < 0 else -20, 40,
                          False, P(INK, 1, stroke=10))
    text(c, "AHHH~ LEGA!", 540, 1220, 150, fill=WHITE, t=t, t0=35.46, rot=-4, seed=24)


def s_lena(c, t, lt):
    T = 36.42
    halftone(c, 540, 760, 480, 380, BLUE, t, T, seed=54, off=INK, alpha=0.75)
    moon = skia.Op(skia.Path().addCircle(830, 420, 110), skia.Path().addCircle(885, 380, 98),
                   skia.PathOp.kDifference_PathOp)
    c.drawPath(moon, P(INK, 1, stroke=10))
    paint_fill(c, moon, YEL)
    for j, (x, y) in enumerate([(160, 440), (330, 330), (650, 360), (960, 640)]):
        sparkle(c, x, y, 30, YEL, t, T + 0.05 * j, rot=q2(t) * 30)
    draw_product(c, "set-tilam", 520, 850, 880, 560, t, rot=-3, scale=slam(q2(t), T, 0.16, 1.3), seed=330)
    zzz(c, 160, 640, 120, t, T + 0.2)
    text(c, "TIDUR\nPUN LENA", 540, 1240, 160, fill=WHITE, t=t, t0=36.84, rot=-4, seed=25)


def s_lain(c, t, lt):
    T = 37.7
    for i, (x, y, r, c_) in enumerate([(300, 640, 260, PINK), (780, 600, 240, CYAN), (540, 960, 300, YEL),
                                       (200, 1100, 160, CYAN), (900, 1050, 170, PINK)]):
        splat(c, x, y, r, c_, t, T + 0.05 * i, seed=60 + i, rot=i * 50)
    for j in range(10):
        a = j / 10 * 2 * math.pi
        sparkle(c, 540 + math.cos(a) * 430, 820 + math.sin(a) * 470, 40, WHITE, t, 38.42 + j * 0.03, rot=q2(t) * 50)
    mtext(c, "HIDUP TERUS", 540, 560, 110, t=t, t0=T)
    text(c, "RASA\nLAIN!", 540, 920, 250, fill=WHITE, t=t, t0=38.42, rot=-5, seed=26)


def s_bulan(c, t, lt):
    T = 39.34
    halftone(c, 540, 780, 460, 380, PINK, t, T, seed=56)
    if t < 40.3:
        calendar(c, 540, 800, 280, t, 39.52)
        brush(c, [(300, 640), (780, 600), (820, 1000), (280, 1020), (310, 620)], 18, RED, t, 39.82, 0.3, seed=110)
        text(c, "DAN BULAN NI,", 540, 420, 130, fill=YEL, t=t, t0=39.52, rot=-4, seed=27)
        return
    # marquee strip of all products
    tape(c, 540, 820, 1300, 400, WHITE, -4, seed=3)
    off = (q2(t) - 40.3) * 900
    for i in range(12):
        name = PRODUCTS[i % 8]
        x = 1300 - off + i * 260 - 600
        draw_product(c, name, x, 830 - (i % 2) * 20, 210, 300, t, rot=-4, seed=400 + i, chroma=0.5)
    text(c, "SEMUA PRODUK\nCOWAY", 540, 470, 140, fill=WHITE, t=t, t0=40.3, rot=-4, seed=28)
    text(c, "CUMA...", 540, 1180, 170, fill=YEL, t=t, t0=41.3, rot=-3, seed=29)


def s_rm20(c, t, lt):
    T = 41.46
    radial_lines(c, 540, 800, 420, 1300, 50, INK, t, seed=9, width=9)
    burst(c, 540, 800, 520, t, T, seed=60, fill=YEL, edge=PINK)
    rng = np.random.default_rng(9)
    for i in range(16):
        a = rng.uniform(0, 2 * math.pi)
        sp = rng.uniform(500, 1100)
        dt = q2(t) - T
        if dt > 0:
            x = 540 + math.cos(a) * sp * dt
            y = 800 + math.sin(a) * sp * dt + 900 * dt * dt
            coin(c, x, y, rng.uniform(34, 56), rot=dt * 900 + i * 40)
    text(c, "RM20", 540, 760, 330, fill=WHITE, t=t, t0=T, rot=-6, seed=30, ow=40, shadow=RED)
    text(c, "JE!", 800, 1010, 170, fill=PINK, t=t, t0=42.44, rot=10, seed=31)


def s_yasemua(c, t, lt):
    T = 42.9
    splat(c, 540, 800, 300, CYAN, t, T, seed=70)
    for i, name in enumerate(PRODUCTS):
        a = i / 8 * 2 * math.pi + q2(t) * 1.6
        x = 540 + math.cos(a) * 380
        y = 800 + math.sin(a) * 470
        draw_product(c, name, x, y, 220, 250, t, rot=math.sin(a) * 10, scale=popin(q2(t), T + 0.04 * i, 0.16),
                     seed=500 + i, chroma=0.5)
    text(c, "YA,\nSEMUA!", 540, 800, 200, fill=YEL, t=t, t0=T, rot=-5, seed=32)


def s_ingat(c, t, lt):
    T = 44.3
    if t < 45.1:
        splat(c, 540, 800, 380, RED, t, T, seed=72)
        text(c, "TAPI\nINGAT!", 540, 800, 240, fill=WHITE, t=t, t0=44.52, rot=-6, seed=33)
        text(c, "!", 880, 560, 300, fill=YEL, t=t, t0=44.6, rot=12, seed=34)
        return
    halftone(c, 540, 800, 460, 420, CYAN, t, 45.1, seed=58)
    text(c, "PROMO NI", 540, 400, 150, fill=YEL, t=t, t0=45.1, rot=-4, seed=35)
    mtext(c, "last untuk...", 540, 540, 90, t=t, t0=45.52)
    calendar(c, 540, 860, 260, t, 45.9)
    stamp(c, "BULAN NI SAHAJA!", 540, 1190, 116, t, 46.82, rot=-8)


def s_tunggu(c, t, lt):
    T = 47.58
    halftone(c, 540, 800, 440, 420, PINK, t, T, seed=59)
    if t < 48.84:
        k = popin(q2(t), T, 0.2)
        c.save()
        c.translate(540, 820)
        c.scale(k, k)
        c.rotate(math.sin(q2(t) * 18) * 5)
        clock(c, 0, 0, 260, t, speed=10)
        c.restore()
        text(c, "JANGAN TUNGGU", 540, 430, 140, fill=WHITE, t=t, t0=T, rot=-4, seed=36)
        text(c, "BULAN DEPAN!", 540, 1200, 150, fill=YEL, t=t, t0=48.04, rot=-3, seed=37)
        return
    brush(c, [(140, 1180), (330, 980), (470, 1060), (650, 760), (760, 830), (940, 450)], 56, RED, t, 48.84, 0.3,
          arrow=True, under=INK, seed=120)
    mtext(c, "NANTI HARGA...", 540, 430, 100, t=t, t0=48.84)
    text(c, "DAH TAK\nSAMA!", 520, 840, 210, fill=YEL, t=t, t0=49.44, rot=-5, seed=38)


def s_terhad(c, t, lt):
    T = 50.32
    splat(c, 540, 820, 340, YEL, t, T, seed=76)
    text(c, "SLOT PROMO", 540, 520, 150, fill=WHITE, t=t, t0=T, rot=-3, seed=39)
    lvl = 0.94 * eo(prog(q2(t), 50.5, 0.6))
    x0, y0, w, h = 150, 780, 780, 110
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x0 + 10, y0 + 12, w, h), 30, 30), P(PINK))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x0, y0, w, h), 30, 30), P(WHITE))
    if lvl > 0.02:
        paint_fill(c, skia.Path().addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x0 + 12, y0 + 12,
                                                                                   (w - 24) * lvl, h - 24), 20, 20)),
                   RED)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x0, y0, w, h), 30, 30), P(INK, 1, stroke=12))
    mtext(c, f"{int(lvl * 100)}% PENUH", 540, 960, 80, t=t, rot=-2)
    stamp(c, "TERHAD!", 540, 1180, 150, t, 51.12, rot=-9)


def s_dm(c, t, lt):
    T = 52.04
    halftone(c, 820, 430, 260, 200, CYAN, t, T, seed=61)
    mtext(c, "SEBELUM TERLEPAS,", 540, 420, 86, t=t, t0=T)
    chat_bubble(c, 540, 780, 900, 420, t, 52.96)
    text(c, "DM SAYA\nSEKARANG!", 540, 780, 170, fill=BLUE, t=t, t0=52.96, rot=-4, seed=40, shadow=YEL)
    if t > 53.1:
        k = popin(q2(t), 53.1, 0.15)
        c.drawCircle(950, 590, 70 * k, P(INK))
        c.drawCircle(950, 590, 60 * k, P(RED))
        if k > 0.5:
            f = font("bang", 80 * k)
            c.drawString("1", 950 - f.measureText("1") / 2, 590 + 28 * k, f, P(WHITE))
    label(c, "@ EPPY COWAY", 540, 1170, t, 54.1, size=100, c_=PINK, fg=WHITE, seed=7)
    if t > 54.1:
        brush(c, [(170, 1300), (480, 1290), (900, 1300)], 18, INK, t, 54.3, 0.25, seed=130)


def s_settle(c, t, lt):
    T = 55.82
    splat(c, 540, 800, 380, YEL, t, T, seed=78)
    check(c, 560, 760, 220, t, T + 0.05)
    text(c, "SAYA\nSETTLEKAN!", 540, 1090, 160, fill=WHITE, t=t, t0=56.26, rot=-4, seed=41)
    mtext(c, "UNTUK AWAK!", 560, 1300, 84, t=t, t0=56.84, fill=PINK)


def s_end(c, t, lt):
    T = 57.2
    halftone(c, 540, 820, 500, 480, YEL, t, T, seed=62, off=None, alpha=0.8)
    for i, (x, y, r, c_) in enumerate([(170, 470, 150, PINK), (930, 520, 140, CYAN), (150, 1200, 140, CYAN),
                                       (940, 1180, 150, PINK)]):
        splat(c, x, y, r, c_, t, T + 0.04 * i, seed=80 + i, rot=i * 60)
    house(c, 540, 880, 420, INK, eo(prog(q2(t), T, 0.35)), 18)
    for i, name in enumerate(PRODUCTS):
        x = 270 + (i % 4) * 180
        y = 870 + (i // 4) * 200
        draw_product(c, name, x, y, 150, 180, t, rot=(-4, 5)[i % 2], scale=popin(q2(t), T + 0.2 + 0.05 * i, 0.16),
                     seed=600 + i, chroma=0.4)
    text(c, "RUMAH SELESA", 540, 390, 150, fill=WHITE, t=t, t0=57.94, rot=-4, seed=42)
    text(c, "BERMULA HARI NI!", 540, 1330, 130, fill=YEL, t=t, t0=58.32, rot=-3, seed=43)


SCENES = [(0.0, s_hook), (0.98, s_penat), (2.96, s_lenguh), (4.0, s_habuk), (5.6, s_fikir), (9.14, s_dulu),
          (10.98, s_keruh), (12.26, s_berat), (14.14, s_tilam_bad), (15.8, s_upgrade), (16.98, s_mahal),
          (18.36, s_tapi), (20.24, s_coway)] + [(PARADE[i][0], s_parade(i)) for i in range(8)] + [
          (28.9, s_semua), (31.2, s_bersih), (33.0, s_segar), (33.96, s_urut), (36.42, s_lena), (37.7, s_lain),
          (39.34, s_bulan), (41.46, s_rm20), (42.9, s_yasemua), (44.3, s_ingat), (47.58, s_tunggu),
          (50.32, s_terhad), (52.04, s_dm), (55.82, s_settle), (57.2, s_end)]

# camera kicks: (time, strength)
KICKS = [(0.18, 14), (1.54, 26), (3.28, 18), (4.64, 16), (11.0, 14), (13.22, 30), (17.14, 24), (20.24, 34),
         (28.58, 14), (30.46, 18), (35.46, 14), (38.42, 16), (41.46, 36), (44.52, 18), (46.82, 20), (51.12, 22),
         (52.96, 16), (57.94, 16)] + [(p[0], 18) for p in PARADE]
FLASH = [20.24, 41.46]


# ------------------------------------------------------------------ captions
WORDS = json.load(open(os.path.join(HERE, "captions.json")))


NOBREAK = {"massage", "washer", "penapis", "peti", "set", "outdoor", "eppy", "di", "satu"}


def build_chunks(words, maxw=3):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        end = w["w"][-1] in ",.?!"
        gap = i + 1 < len(words) and words[i + 1]["s"] - w["e"] > 0.35
        glue = w["w"].lower() in NOBREAK
        if end or gap or (len(cur) >= maxw and not glue):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    out = []
    for k, ch in enumerate(chunks):
        s = words[ch[0]]["s"] - 0.05
        e = words[chunks[k + 1][0]]["s"] - 0.05 if k + 1 < len(chunks) else words[ch[-1]]["e"] + 0.6
        e = min(e, words[ch[-1]]["e"] + 0.7)
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)


def draw_captions(c, t):
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        f = font("pop", 54)
        words = [WORDS[i]["w"].upper() for i in ch]
        sp = 16
        widths = [f.measureText(w) for w in words]
        total = sum(widths) + sp * (len(words) - 1)
        x = CX - total / 2
        y = 1530
        k = popin(t, s, 0.12)
        c.save()
        c.translate(CX, y)
        c.scale(k, k)
        c.translate(-CX, -y)
        tape(c, CX, y, total + 70, 96, WHITE, -1.5, seed=len(ch) + int(s * 10) % 5, alpha=0.95)
        c.save()
        c.translate(CX, y)
        c.rotate(-1.5)
        c.translate(-CX, -y)
        for i, w in zip(ch, words):
            ww = f.measureText(w)
            if WORDS[i]["s"] - 0.03 <= t:
                live = t < WORDS[i]["e"] + 0.15 or i == ch[-1] and t < e
                if live and WORDS[i]["s"] - 0.03 <= t < (WORDS[ch[ch.index(i) + 1]]["s"] if i != ch[-1] else e):
                    c.drawRect(skia.Rect.MakeXYWH(x - 8, y - 32, ww + 16, 62), P(YEL, 0.95))
                c.drawString(w, x, y + 19, f, P(INK))
            else:
                c.drawString(w, x, y + 19, f, P(INK, 0.35))
            x += ww + sp
        c.restore()
        c.restore()


# ------------------------------------------------------------------ frame
def camera(t):
    dx = dy = rot = 0.0
    z = 1.0
    for t0, a in KICKS:
        d = decay(q2(t), t0, 7)
        if d > 0.01:
            r = np.random.default_rng(step(t) + int(t0 * 100))
            dx += r.uniform(-1, 1) * a * d
            dy += r.uniform(-1, 1) * a * d
            z += 0.05 * d * a / 30
    rot = math.sin(t * 0.7) * 0.6
    return dx, dy, rot, z


def draw_frame(c, frame):
    t = frame / FPS
    bx, by = jit(t, 999, 4)
    c.drawImage(PAPER_IMG, -30 + bx, -30 + by, SAMP, None)
    dx, dy, rot, z = camera(t)
    c.save()
    c.translate(CX + dx, STAGE_Y + dy)
    c.rotate(rot)
    c.scale(z, z)
    c.translate(-CX, -STAGE_Y + 30)
    for i, (t0, fn) in enumerate(SCENES):
        t1 = SCENES[i + 1][0] if i + 1 < len(SCENES) else DUR + 1
        if t0 <= t < t1:
            fn(c, t, t - t0)
    c.restore()
    if t < 57.2:
        draw_captions(c, t)
    for ft in FLASH:   # two-frame white flash
        if 0 <= t - ft < 2 / FPS:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, 0.85))
    g = skia.Paint()
    g.setBlendMode(skia.BlendMode.kOverlay)
    g.setAlphaf(0.16)
    c.save()
    c.scale(2, 2)
    c.drawImage(GRAIN[step(t) % 4], 0, 0, SAMP, g)
    c.restore()
    if t > DUR - 0.5:   # fade out
        c.drawRect(skia.Rect.MakeWH(W, H), P(INK, prog(t, DUR - 0.5, 0.5)))


def new_surface():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    return buf, surf


def render_range(args):
    start, end, path = args
    buf, surf = new_surface()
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


def still(t, path):
    buf, surf = new_surface()
    c = surf.getCanvas()
    draw_frame(c, int(round(t * FPS)))
    surf.flushAndSubmit()
    Image.fromarray(buf[..., :3].copy()).save(path)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        for i in range(2, len(sys.argv) - 1, 2):
            still(float(sys.argv[i]), sys.argv[i + 1])
        return
    tmp = os.path.join(BUILD, "_parts")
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
                    os.path.join(BUILD, "_video_only.mp4")], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", os.path.join(BUILD, "_video_only.mp4"))


if __name__ == "__main__":
    main()
