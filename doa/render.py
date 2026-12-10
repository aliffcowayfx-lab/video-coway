#!/usr/bin/env python3
"""Render "Doa Malam Jumaat & 1 Rejab" (1080x1920, 30 fps), frame by frame, synced to the
voiceover's word timings in doa/captions.json.

    python3 doa/render.py                      # full render -> doa/output/_video_only.mp4
    python3 doa/render.py --still 10.9 a.png   # one frame, for checking
"""
import json
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
import skia
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "output")
W, H, FPS = 1080, 1920, 30
DUR = 31.0
NFRAMES = int(round(DUR * FPS))
CX = W / 2


# ------------------------------------------------------------------ colours
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def col(h, a=1.0):
    r, g, b = hx(h) if isinstance(h, str) else h
    return skia.ColorSetARGB(int(255 * max(0, min(1, a))), int(r), int(g), int(b))


GOLD, GOLD_B, GOLD_D = "#F2C46D", "#FFE6A3", "#B8862F"
CREAM, WHITE, INK = "#FFF4DC", "#FFFFFF", "#061026"
EMERALD, TEAL, NIGHT = "#22C79A", "#3FD8D0", "#0A1A3A"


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


def pop(t, t0, d=0.4):
    return eob(prog(t, t0, d)) if t >= t0 else 0.0


def decay(t, t0, k=6.0):
    return math.exp(-(t - t0) * k) if t >= t0 else 0.0


def lerp(a, b, f):
    return a + (b - a) * f


# ------------------------------------------------------------------ fonts
FONT_FILES = {
    "cinzel": os.path.join(HERE, "fonts", "Cinzel-Black.ttf"),
    "cinzelb": os.path.join(HERE, "fonts", "Cinzel-Bold.ttf"),
    "black": os.path.join(REPO, "video", "fonts", "Poppins-Black.ttf"),
    "xb": os.path.join(REPO, "video", "fonts", "Poppins-ExtraBold.ttf"),
    "bold": os.path.join(REPO, "video", "fonts", "Poppins-Bold.ttf"),
}
TF = {k: skia.Typeface.MakeFromFile(v) for k, v in FONT_FILES.items()}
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

# Arabic text is shaped by Pillow + libraqm (skia-python has no shaper) and drawn as a tinted mask.
AR_FONTS = {"amiri": os.path.join(HERE, "fonts", "Amiri-Arabic-Bold.ttf"),
            "ruqaa": os.path.join(HERE, "fonts", "ArefRuqaa-Arabic-Bold.ttf")}


def make_ar(s, fnt, size=220):
    f = ImageFont.truetype(AR_FONTS[fnt], size, layout_engine=ImageFont.Layout.RAQM)
    d = ImageDraw.Draw(Image.new("L", (10, 10)))
    x0, y0, x1, y1 = d.textbbox((0, 0), s, font=f, direction="rtl")
    pad = 30
    im = Image.new("L", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - x0, pad - y0), s, font=f, fill=255, direction="rtl")
    a = np.asarray(im)
    rgba = np.zeros(a.shape + (4,), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = a
    return skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType)


AR = {
    "jumuah": make_ar("الجُمُعَة", "ruqaa"),
    "rejab": make_ar("رَجَب", "ruqaa"),
    "umm": make_ar("الأُمّ", "amiri"),
    "amin": make_ar("آمِين يَا رَبَّ الْعَالَمِين", "amiri"),
    "dua": make_ar("الدُّعَاء", "ruqaa"),
}


def draw_ar(c, key, x, y, w, colr=GOLD_B, alpha=1.0, glow=None, reveal=1.0):
    """Draw Arabic text centred at (x, y), scaled to width w. reveal wipes in right-to-left."""
    if alpha <= 0.004 or w <= 1:
        return
    img = AR[key]
    s = w / img.width()
    h = img.height() * s
    rect = skia.Rect.MakeXYWH(x - w / 2, y - h / 2, w, h)
    c.save()
    if reveal < 1:
        c.clipRect(skia.Rect.MakeLTRB(x + w / 2 - w * reveal - 2, y - h, x + w / 2 + 4, y + h))
    if glow:
        p = skia.Paint(AntiAlias=True)
        p.setColorFilter(skia.ColorFilters.Blend(col(glow, 0.9 * alpha), skia.BlendMode.kSrcIn))
        p.setImageFilter(skia.ImageFilters.Blur(w * 0.02, w * 0.02))
        c.drawImageRect(img, rect, SAMP, p)
    p = skia.Paint(AntiAlias=True)
    p.setColorFilter(skia.ColorFilters.Blend(col(colr, alpha), skia.BlendMode.kSrcIn))
    c.drawImageRect(img, rect, SAMP, p)
    c.restore()


# ------------------------------------------------------------------ primitives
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


def text(c, s, x, y, size, colr=WHITE, fnt="cinzel", stroke=0, stroke_col=INK, shadow=0.0,
         alpha=1.0, scale=1.0, glow=None, align="c", spacing=0.0, maxw=None):
    if alpha <= 0.004 or scale <= 0.002 or not s:
        return 0
    f = font(fnt, size)
    w = f.measureText(s) + spacing * (len(s) - 1)
    if maxw and w * scale > maxw:
        scale = maxw / w
    m = f.getMetrics()
    base = -(m.fAscent + m.fDescent) / 2
    ox = -w / 2 if align == "c" else (0 if align == "l" else -w)
    c.save()
    c.translate(x, y)
    c.scale(scale, scale)

    def draw(p, dy=0):
        if spacing:
            xx = ox
            for ch in s:
                c.drawString(ch, xx, base + dy, f, p)
                xx += f.measureText(ch) + spacing
        else:
            c.drawString(s, ox, base + dy, f, p)

    if glow:
        draw(P(glow, 0.75 * alpha, blur=size * 0.25))
    if shadow:
        draw(P("#000000", 0.55 * shadow * alpha, blur=size * 0.1), size * 0.07)
    if stroke:
        draw(P(stroke_col, alpha, stroke=stroke))
    draw(P(colr, alpha))
    c.restore()
    return w * scale


def gold_text(c, s, x, y, size, alpha=1.0, scale=1.0, fnt="cinzel", glow=GOLD, maxw=None, spacing=0.0):
    """Text with a vertical gold gradient and a dark outline."""
    if alpha <= 0.004 or scale <= 0.002:
        return 0
    f = font(fnt, size)
    w = f.measureText(s) + spacing * (len(s) - 1)
    if maxw and w * scale > maxw:
        scale = maxw / w
    m = f.getMetrics()
    base = -(m.fAscent + m.fDescent) / 2
    c.save()
    c.translate(x, y)
    c.scale(scale, scale)
    ox = -w / 2

    def draw(p, dy=0):
        xx = ox
        if spacing:
            for ch in s:
                c.drawString(ch, xx, base + dy, f, p)
                xx += f.measureText(ch) + spacing
        else:
            c.drawString(s, ox, base + dy, f, p)

    if glow:
        draw(P(glow, 0.55 * alpha, blur=size * 0.3))
    draw(P("#000000", 0.5 * alpha, blur=size * 0.08), size * 0.06)
    draw(P(INK, alpha, stroke=size * 0.09))
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(0, -size * 0.45), skia.Point(0, size * 0.4)],
        [col("#FFF7D6", alpha), col(GOLD_B, alpha), col(GOLD, alpha), col(GOLD_D, alpha)], [0, 0.35, 0.6, 1]))
    draw(p)
    c.restore()
    return w * scale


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
    """The first fraction f of every contour of path (for draw-on animations)."""
    if f >= 1:
        return path
    d = skia.Path()
    if f > 0:
        pm = skia.PathMeasure(path, False, 400.0)
        while True:
            seg = skia.Path()
            pm.getSegment(0, pm.getLength() * f, seg, True)
            d.addPath(seg)
            if not pm.nextContour():
                break
    return d


def poly(pts, close=True):
    p = skia.Path()
    for i, (x, y) in enumerate(pts):
        p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
    if close:
        p.close()
    return p


def star8(cx, cy, r, rot=0.0):
    """Rub el hizb: two overlapping squares."""
    pts = []
    for i in range(16):
        a = math.radians(rot + i * 22.5 - 90)
        rr = r if i % 2 == 0 else r * 0.7654 * 1.0
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return poly(pts)


def star_poly(cx, cy, r, n, k, rot=0.0):
    p = skia.Path()
    for start in range(math.gcd(n, k)):
        idx = start
        for j in range(n // math.gcd(n, k) + 1):
            a = math.radians(rot + idx * 360 / n - 90)
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            p.moveTo(x, y) if j == 0 else p.lineTo(x, y)
            idx = (idx + k) % n
    return p


def heart_path(cx, cy, s):
    pts = []
    for i in range(120):
        u = i / 120 * 2 * math.pi
        x = 16 * math.sin(u) ** 3
        y = 13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)
        pts.append((cx + x * s / 17, cy - y * s / 17 - s * 0.12))
    return poly(pts)


def sparkle(c, x, y, r, colr, a, rot=0):
    if a <= 0.01 or r <= 0:
        return
    pts = []
    for i in range(8):
        ang = math.radians(rot + i * 45)
        rr = r if i % 2 == 0 else r * 0.2
        pts.append((x + math.cos(ang) * rr, y + math.sin(ang) * rr))
    c.drawCircle(x, y, r * 0.7, P(colr, a * 0.45, blur=r * 0.5))
    c.drawPath(poly(pts), P(colr, a))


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


def shockwave(c, x, y, t, t0, rmax=520, colr=GOLD_B, d=0.7, w=10):
    if t < t0 or t > t0 + d:
        return
    k = prog(t, t0, d)
    c.drawCircle(x, y, 40 + rmax * eo(k), P(colr, 0.8 * (1 - k), stroke=w * (1 - k) + 1))


# ------------------------------------------------------------------ voice envelope
def load_env():
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "assets", "voiceover.mp3"),
         "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop = 16000 // FPS
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(a) else 0
                    for i in range(NFRAMES)])
    rms = rms / (np.percentile(rms[rms > 0], 95) + 1e-9)
    out = np.zeros(NFRAMES)
    v = 0.0
    for i, x in enumerate(np.clip(rms, 0, 1.2)):
        v = x if x > v else v * 0.85 + x * 0.15
        out[i] = v
    return np.clip(out, 0, 1)


ENV = load_env()


def env(t):
    return float(ENV[min(NFRAMES - 1, max(0, int(t * FPS)))])


# ------------------------------------------------------------------ static art (recorded once)
def record(fn, w=W, h=H):
    rec = skia.PictureRecorder()
    c = rec.beginRecording(skia.Rect.MakeWH(w, h))
    fn(c)
    return rec.finishRecordingAsPicture()


def _pattern(c):
    """Islamic 8-fold tiling: octagrams with linking crosses, faint gold lines."""
    s = 180
    p = skia.Path()
    for gy in range(-8, 9):
        for gx in range(-8, 9):
            x, y = gx * s, gy * s
            p.addPath(star8(x, y, s * 0.5, 0))
            p.addPath(star8(x, y, s * 0.26, 22.5))
            p.moveTo(x + s * 0.5, y)
            p.lineTo(x + s * 0.5, y)
    c.drawPath(p, P(GOLD, 1.0, stroke=2.2))
    dots = skia.Path()
    for gy in range(-8, 9):
        for gx in range(-8, 9):
            dots.addCircle(gx * s + s / 2, gy * s + s / 2, 4)
    c.drawPath(dots, P(GOLD, 1.0))


PATTERN = record(_pattern)


def mandala_path(r):
    p = skia.Path()
    p.addCircle(0, 0, r)
    p.addCircle(0, 0, r * 0.93)
    p.addPath(star_poly(0, 0, r * 0.9, 16, 6))
    p.addPath(star8(0, 0, r * 0.62, 0))
    p.addPath(star8(0, 0, r * 0.62, 22.5))
    p.addCircle(0, 0, r * 0.47)
    p.addPath(star_poly(0, 0, r * 0.45, 12, 5, 15))
    p.addPath(star8(0, 0, r * 0.25, 0))
    p.addCircle(0, 0, r * 0.12)
    for i in range(32):
        a = math.radians(i * 360 / 32)
        p.addCircle(math.cos(a) * r * 0.965, math.sin(a) * r * 0.965, r * 0.012)
    return p


MANDALA = mandala_path(1.0)


def draw_mandala(c, x, y, r, rot, alpha, f=1.0, colr=GOLD, width=3.0, glow=True):
    if alpha <= 0.004 or r <= 1:
        return
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(r, r)
    path = partial(MANDALA, f)
    if glow:
        c.drawPath(path, P(colr, 0.5 * alpha, stroke=width * 3 / r, blur=6 / r))
    c.drawPath(path, P(colr, alpha, stroke=width / r))
    c.restore()


def mosque_path():
    """Silhouette along the bottom: central dome, two side domes, two minarets."""
    p = skia.Path()
    base = H + 10
    p.addRect(skia.Rect.MakeLTRB(-20, 1760, W + 20, base))
    # central dome (onion)
    d = skia.Path()
    d.moveTo(CX - 210, 1700)
    d.cubicTo(CX - 230, 1590, CX - 120, 1540, CX - 20, 1490)
    d.lineTo(CX, 1440)
    d.lineTo(CX + 20, 1490)
    d.cubicTo(CX + 120, 1540, CX + 230, 1590, CX + 210, 1700)
    d.close()
    p.addPath(d)
    p.addRect(skia.Rect.MakeLTRB(CX - 250, 1690, CX + 250, base))
    p.addRect(skia.Rect.MakeLTRB(CX - 3, 1395, CX + 3, 1450))
    for sx in (-1, 1):
        x = CX + sx * 330
        dd = skia.Path()
        dd.moveTo(x - 100, 1760)
        dd.cubicTo(x - 110, 1690, x - 50, 1660, x, 1630)
        dd.cubicTo(x + 50, 1660, x + 110, 1690, x + 100, 1760)
        dd.close()
        p.addPath(dd)
        p.addRect(skia.Rect.MakeLTRB(x - 130, 1745, x + 130, base))
        # minaret
        mx = CX + sx * 480
        p.addRect(skia.Rect.MakeLTRB(mx - 26, 1420, mx + 26, base))
        p.addRect(skia.Rect.MakeLTRB(mx - 40, 1500, mx + 40, 1518))
        p.addRect(skia.Rect.MakeLTRB(mx - 36, 1640, mx + 36, 1656))
        p.addPath(poly([(mx - 30, 1422), (mx, 1330), (mx + 30, 1422)]))
        p.addRect(skia.Rect.MakeLTRB(mx - 2, 1300, mx + 2, 1335))
    return p


MOSQUE = mosque_path()


def crescent_path(cx, cy, r, rot=-25):
    a = skia.Path()
    a.addCircle(cx, cy, r)
    b = skia.Path()
    ang = math.radians(rot)
    b.addCircle(cx + r * 0.42 * math.cos(ang), cy + r * 0.42 * math.sin(ang), r * 0.86)
    return skia.Op(a, b, skia.PathOp.kDifference_PathOp)


_rng = np.random.default_rng(11)
STARS = [(float(_rng.uniform(0, W)), float(_rng.uniform(0, H * 0.78) ** 1.0), float(_rng.uniform(0.8, 3.2)),
          float(_rng.uniform(0, 6.28)), float(_rng.uniform(0.6, 2.2))) for _ in range(260)]
MOTES = [(float(_rng.uniform(0, W)), float(_rng.uniform(0, 1)), float(_rng.uniform(1.5, 5)),
          float(_rng.uniform(0.04, 0.11)), float(_rng.uniform(0, 6.28))) for _ in range(70)]
GRAIN = []
for _ in range(6):
    n = _rng.integers(0, 256, (H // 2, W // 2), dtype=np.uint8)
    GRAIN.append(skia.Image.fromarray(np.stack([n, n, n, np.full_like(n, 255)], -1),
                                      colorType=skia.kRGBA_8888_ColorType))


# ------------------------------------------------------------------ captions
WORDS = json.load(open(os.path.join(HERE, "captions.json")))
CAP_ON = [(3.0, 27.2)]  # intro and the closing "Amin" carry their words as big graphics


def build_chunks(words):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        if (nxt is None or len(cur) >= 3 or w["w"][-1] in ".,?" or nxt["s"] - w["e"] > 0.3
                or len(txt) + len(nxt["w"]) > 18):
            chunks.append(cur)
            cur = []
    out = []
    for i, ch in enumerate(chunks):
        s = ch[0]["s"] - 0.06
        e = ch[-1]["e"] + 0.4
        if i + 1 < len(chunks) and chunks[i + 1][0]["s"] - ch[-1]["e"] < 0.8:
            e = max(ch[-1]["e"], min(e, chunks[i + 1][0]["s"] - 0.06))
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)


def clean(w):
    return w.strip(".,?").upper()


def draw_captions(c, t):
    if not any(a <= t < b for a, b in CAP_ON):
        return
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        size = 66
        f = font("black", size)
        gap = 22
        widths = [f.measureText(clean(w["w"])) for w in ch]
        act = [w["s"] - 0.03 <= t < w["e"] + 0.02 for w in ch]
        scs = [1.0 + 0.12 * eob(prog(t, w["s"] - 0.03, 0.18)) if a else 1.0 for w, a in zip(ch, act)]
        total = sum(wd * sc for wd, sc in zip(widths, scs)) + gap * (len(ch) - 1)
        k = min(1.0, 940 / total)
        a_in = eo(prog(t, s, 0.12))
        a_out = 1 - prog(t, e - 0.1, 0.1)
        y = 1405 + (1 - a_in) * 26
        c.save()
        c.translate(CX, y)
        c.scale(k, k)
        c.translate(-CX, -y)
        x = CX - total / 2
        for w, wd, sc, active in zip(ch, widths, scs, act):
            spoken = t >= w["s"] - 0.03
            colr = GOLD_B if active else (WHITE if spoken else "#AFC2D8")
            text(c, clean(w["w"]), x + wd * sc / 2, y, size, colr, "black", stroke=12, shadow=1,
                 alpha=a_in * a_out * (1 if spoken else 0.7), scale=sc,
                 glow=GOLD if active else None)
            x += wd * sc + gap
        c.restore()


# ------------------------------------------------------------------ hits (flash + camera punch)
HITS = [(2.45, 1.0), (4.1, 0.5), (4.94, 0.5), (5.95, 0.6), (8.16, 0.7), (10.98, 0.6), (12.54, 0.5),
        (14.76, 0.45), (16.42, 0.45), (17.98, 0.45), (19.7, 0.45), (21.56, 0.45), (23.16, 0.45),
        (25.18, 0.6), (27.42, 1.0)]


def camera(t):
    z = 1.0 + 0.012 * math.sin(t * 0.5)
    dx = 6 * math.sin(t * 0.37)
    dy = 5 * math.sin(t * 0.29 + 1)
    for th, g in HITS:
        if t >= th:
            k = decay(t, th, 7)
            z += 0.035 * g * k
            dy += 10 * g * k * math.sin((t - th) * 40)
    return dx, dy, z


# ------------------------------------------------------------------ background
def moon_state(t):
    """Hero moon in the intro, then a small moon in the top-right corner."""
    k = eio(prog(t, 2.75, 0.75))
    x = lerp(CX, 935, k)
    y = lerp(600, 190, k)
    r = lerp(185, 52, k) * (0.6 + 0.4 * eo(prog(t, 0, 0.8)))
    return x, y, r


def draw_moon(c, t):
    x, y, r = moon_state(t)
    e = env(t)
    soft_circle(c, x, y, r * 3.2, "#9FC8FF", 0.10 + 0.05 * e)
    soft_circle(c, x, y, r * 1.9, GOLD_B, 0.16 + 0.08 * e)
    path = crescent_path(x, y, r)
    c.drawPath(path, P(GOLD_B, 0.8, blur=r * 0.15))
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(x - r, y - r), skia.Point(x + r, y + r)], [col("#FFFBEA"), col(GOLD_B), col(GOLD)]))
    c.drawPath(path, p)
    # little star beside the crescent
    sparkle(c, x + r * 0.55, y - r * 0.15, r * 0.22, "#FFFBEA", 0.95, t * 20)


def draw_bg(c, t):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(0, 0), skia.Point(0, H)],
        [col("#030716"), col("#081A3D"), col("#0E2E52"), col("#12395A")], [0, 0.45, 0.8, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    e = env(t)
    # forgiveness glow builds after "diampunkan"
    lift = eo(prog(t, 25.2, 1.6)) * (1 - prog(t, 30.0, 1.0))
    soft_circle(c, CX, 820, 1100, "#3A6FB0", 0.20 + 0.10 * e + 0.25 * lift)
    soft_circle(c, 180, 380, 520, "#5B3FA8", 0.10)
    soft_circle(c, 900, 1250, 600, "#1B7F86", 0.12)
    # rotating geometric pattern
    c.save()
    c.translate(CX, 820)
    c.rotate(t * 2.2)
    g = 1.0 + 0.02 * math.sin(t * 0.6)
    c.scale(g, g)
    pp = skia.Paint()
    pp.setAlphaf(0.065 + 0.04 * e + 0.05 * lift)
    c.drawPicture(PATTERN, None, pp)
    c.restore()
    # stars
    for (x, y, r, ph, sp) in STARS:
        a = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * sp + ph))
        a *= clamp(1.2 - y / (H * 0.8))
        c.drawCircle(x, y, r * 0.6, P(WHITE, 0.8 * a))
        if r > 2.6:
            sparkle(c, x, y, r * 2.4, "#FFFBEA", 0.6 * a, ph * 50)
    draw_moon(c, t)
    # rising light motes ("doa naik ke langit")
    for (x, y0, r, sp, ph) in MOTES:
        y = H * 1.05 - ((y0 + t * sp) % 1.1) * H
        xx = x + 26 * math.sin(t * 0.8 + ph)
        a = (0.25 + 0.5 * e + 0.4 * lift) * clamp(y / H * 1.6) * clamp((H - y) / 300)
        c.drawCircle(xx, y, r * 2.2, P(GOLD_B, 0.25 * a, blur=r * 1.6))
        c.drawCircle(xx, y, r * 0.6, P("#FFF7DA", a))
    # mosque silhouette with a gold rim
    c.save()
    c.translate(0, 70)
    c.drawPath(MOSQUE, P(GOLD, 0.35, stroke=6, blur=8))
    c.drawPath(MOSQUE, P("#040A1C", 1.0))
    c.drawPath(MOSQUE, P(GOLD, 0.45, stroke=2))
    # windows glow
    for wx in (CX - 150, CX - 50, CX + 50, CX + 150):
        rrect(c, wx - 18, 1760, 36, 70, 18, P(GOLD, 0.22 + 0.12 * e))
    c.restore()


def draw_overlay(c, t, frame):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(
        skia.Point(CX, H * 0.45), H * 0.72, [col("#000000", 0), col("#000000", 0), col("#000000", 0.6)],
        [0, 0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    for th, g in HITS:
        if th <= t < th + 0.4:
            c.drawRect(skia.Rect.MakeWH(W, H), P("#FFF1C9", 0.22 * g * decay(t, th, 9)))
    gp = skia.Paint()
    gp.setAlphaf(0.045)
    gp.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(GRAIN[frame % len(GRAIN)], skia.Rect.MakeWH(W, H), SAMP, gp)
    # fade in / out
    a = max(1 - prog(t, 0, 0.35), prog(t, DUR - 0.6, 0.6))
    if a > 0:
        c.drawRect(skia.Rect.MakeWH(W, H), P("#000000", a))


# ------------------------------------------------------------------ badges and icons
def medallion(c, x, y, r, t, alpha=1.0, rot=0.0, glow_a=0.6):
    """Octagram frame used for every badge."""
    if alpha <= 0.004 or r <= 1:
        return
    soft_circle(c, x, y, r * 1.7, GOLD, glow_a * 0.5 * alpha)
    outer = star8(x, y, r, rot)
    c.drawPath(outer, P("#000000", 0.5 * alpha, blur=r * 0.12))
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y - r * 0.3), r * 1.2,
                                               [col("#1E3D70", alpha), col("#0B1838", alpha)]))
    c.drawPath(outer, p)
    c.drawPath(outer, P(GOLD_B, alpha, stroke=max(2, r * 0.05)))
    c.drawPath(star8(x, y, r * 0.86, rot), P(GOLD, 0.7 * alpha, stroke=max(1, r * 0.018)))
    c.drawCircle(x, y, r * 0.66, P(GOLD, 0.55 * alpha, stroke=max(1, r * 0.018)))
    for i in range(8):
        a = math.radians(rot + i * 45 - 90)
        c.drawCircle(x + math.cos(a) * r * 0.93, y + math.sin(a) * r * 0.93, max(1.5, r * 0.025),
                     P(GOLD_B, alpha))


def _ic_paint(a, sw):
    return P(GOLD_B, a, stroke=sw)


def icon_rezeki(c, lt, a):
    sw = 0.1
    for ang, ln in ((-24, 0.8), (24, 0.8), (0, 1.0)):
        c.save()
        c.translate(0, 0.95)
        c.rotate(ang + 3 * math.sin(lt * 2.4 + ang))
        c.drawLine(0, 0, 0, -1.75 * ln, _ic_paint(a, sw))
        for j in range(5):
            k = eob(prog(lt, 0.08 + j * 0.06 + abs(ang) * 0.004, 0.3))
            if k <= 0:
                continue
            yy = -0.55 * ln - j * 0.27 * ln
            for sd in (-1, 1):
                c.save()
                c.translate(sd * 0.11, yy)
                c.rotate(sd * 32)
                c.scale(k, k)
                c.drawOval(skia.Rect.MakeXYWH(-0.08, -0.17, 0.16, 0.34), P(GOLD_B, a))
                c.restore()
        c.restore()


def icon_hutang(c, lt, a):
    k = eo(prog(lt, 0.25, 0.35))
    for sd in (-1, 1):
        c.save()
        c.translate(sd * (0.36 + 0.28 * k), -sd * (0.16 + 0.1 * k))
        c.rotate(-28 + sd * 12 * k)
        rrect(c, -0.42, -0.22, 0.84, 0.44, 0.22, P(GOLD_B, a, stroke=0.13))
        c.restore()
    if k > 0:
        for i in range(6):
            ang = math.radians(i * 60 + 15)
            d = 0.15 + 0.45 * k
            c.drawLine(math.cos(ang) * 0.1, math.sin(ang) * 0.1, math.cos(ang) * d, math.sin(ang) * d,
                       P(WHITE, a * (1 - k) * 0.9 + 0.1 * a, stroke=0.06))
        sparkle(c, 0, 0, 0.22 * (1 - 0.5 * k), WHITE, a)


def icon_sihat(c, lt, a):
    beat = 1 + 0.08 * max(0, math.sin(lt * 7.5)) ** 8
    hp = heart_path(0, 0.05, 0.95 * beat)
    c.drawPath(hp, P(GOLD, 0.25 * a))
    c.drawPath(hp, P(GOLD_B, a, stroke=0.1))
    ecg = poly([(-1.05, 0.05), (-0.45, 0.05), (-0.3, -0.25), (-0.12, 0.45), (0.05, -0.55), (0.2, 0.25),
                (0.32, 0.05), (1.05, 0.05)], close=False)
    c.drawPath(partial(ecg, eo(prog(lt, 0.1, 0.6))), P(WHITE, a, stroke=0.1))


def icon_jodoh(c, lt, a):
    k = eo(prog(lt, 0.05, 0.45))
    for sd in (-1, 1):
        c.drawCircle(sd * lerp(0.75, 0.28, k), 0.18, 0.45, P(GOLD_B, a, stroke=0.12))
    gx, gy = lerp(0.75, 0.28, k), -0.38
    dia = poly([(gx - 0.17, gy), (gx - 0.09, gy - 0.12), (gx + 0.09, gy - 0.12), (gx + 0.17, gy), (gx, gy + 0.18)])
    c.drawPath(dia, P(WHITE, a))
    sparkle(c, gx + 0.25, gy - 0.25, 0.16 * (0.5 + 0.5 * math.sin(lt * 5)), WHITE, a)


def icon_zuriat(c, lt, a):
    g = eo(prog(lt, 0.05, 0.6))
    c.drawArc(skia.Rect.MakeXYWH(-0.8, 0.6, 1.6, 0.6), 180, 180, False, P(GOLD_B, a, stroke=0.1))
    stem = skia.Path().moveTo(0, 0.88)
    stem.cubicTo(0.05, 0.5, -0.08, 0.1, 0, -0.6 * g + 0.88 * (1 - g) * 0)
    c.drawPath(partial(stem, g), P(GOLD_B, a, stroke=0.1))
    for sd, yy, d in ((-1, 0.15, 0.25), (1, -0.15, 0.4)):
        k = eob(prog(lt, d, 0.4))
        if k <= 0:
            continue
        c.save()
        c.translate(0, yy)
        c.scale(sd * k, k)
        leaf = skia.Path().moveTo(0, 0)
        leaf.cubicTo(0.2, -0.35, 0.6, -0.35, 0.75, -0.3)
        leaf.cubicTo(0.6, 0.05, 0.25, 0.12, 0, 0)
        c.drawPath(leaf, P(GOLD, 0.45 * a))
        c.drawPath(leaf, P(GOLD_B, a, stroke=0.08 / max(k, 0.3)))
        c.restore()


def icon_keluarga(c, lt, a):
    c.drawPath(poly([(-0.95, -0.05), (0, -0.9), (0.95, -0.05)], close=False), P(GOLD_B, a, stroke=0.12))
    c.drawPath(poly([(-0.68, -0.25), (-0.68, 0.85), (0.68, 0.85), (0.68, -0.25)], close=False),
               P(GOLD_B, a, stroke=0.12))
    beat = 1 + 0.12 * max(0, math.sin(lt * 7)) ** 8
    k = eob(prog(lt, 0.2, 0.4))
    hp = heart_path(0, 0.35, 0.42 * beat * k)
    c.drawPath(hp, P(GOLD_B, a))


def icon_dosa(c, lt, a):
    drop = skia.Path().moveTo(0, -0.95)
    drop.cubicTo(0.25, -0.5, 0.65, -0.1, 0.65, 0.3)
    drop.cubicTo(0.65, 0.7, 0.35, 0.95, 0, 0.95)
    drop.cubicTo(-0.35, 0.95, -0.65, 0.7, -0.65, 0.3)
    drop.cubicTo(-0.65, -0.1, -0.25, -0.5, 0, -0.95)
    drop.close()
    c.drawPath(drop, P("#9FE6FF", 0.25 * a))
    c.drawPath(drop, P(GOLD_B, a, stroke=0.11))
    c.drawArc(skia.Rect.MakeXYWH(-0.38, 0.0, 0.5, 0.6), 110, 90, False, P(WHITE, 0.8 * a, stroke=0.08))
    for i, (sx, sy) in enumerate(((0.75, -0.55), (-0.8, -0.2), (0.85, 0.5))):
        sparkle(c, sx, sy, 0.18 * (0.6 + 0.4 * math.sin(lt * 6 + i * 2)) * eob(prog(lt, 0.15 + i * 0.1, 0.3)),
                WHITE, a)


DOA = [  # (start time, label, sub, icon) -- the start is the verb that opens each wish
    (14.76, "REZEKI", "diluaskan", icon_rezeki),
    (16.42, "HUTANG", "dilangsaikan", icon_hutang),
    (17.98, "KESIHATAN", "diberikan", icon_sihat),
    (19.70, "JODOH", "yang baik", icon_jodoh),
    (21.56, "ZURIAT", "yang soleh", icon_zuriat),
    (23.16, "KELUARGA", "dibahagiakan", icon_keluarga),
    (25.18, "DOSA", "diampunkan", icon_dosa),
]
RING_C = (CX, 840)
RING_R = 375
SLOT_R = 76


def slot_pos(i):
    a = math.radians(-90 + i * 360 / 7)
    return RING_C[0] + math.cos(a) * RING_R, RING_C[1] + math.sin(a) * RING_R


def doa_times(i):
    s = DOA[i][0]
    n = DOA[i + 1][0] if i + 1 < len(DOA) else 27.3
    fly = min(s + 1.2, n - 0.42)
    return s, fly


def draw_badge(c, i, x, y, r, t, alpha=1.0, label_size=None, above=False, rot=0.0):
    s = DOA[i][0]
    medallion(c, x, y, r, t, alpha, rot)
    c.save()
    c.translate(x, y)
    c.scale(r * 0.42, r * 0.42)
    DOA[i][3](c, t - s, alpha)
    c.restore()
    if label_size:
        ly = y - r - label_size * 0.75 if above else y + r + label_size * 0.85
        text(c, DOA[i][1], x, ly, label_size, CREAM, "black", stroke=label_size * 0.18,
             alpha=alpha, shadow=0.8)


# ------------------------------------------------------------------ praying hands
def _hand():
    """Right hand, palm towards viewer, in units where the hand is ~1.4 tall."""
    parts = [skia.Path().addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(-0.24, -0.08, 0.24, 0.46), 0.16, 0.16))]
    for x, ln in ((-0.18, 0.40), (-0.06, 0.47), (0.06, 0.45), (0.18, 0.36)):
        parts.append(skia.Path().addRRect(
            skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(x - 0.058, -ln, x + 0.058, 0.1), 0.058, 0.058)))
    th = skia.Path().addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(-0.065, -0.32, 0.065, 0.05), 0.065, 0.065))
    m = skia.Matrix()
    m.setRotate(-38)
    m.postTranslate(-0.25, 0.27)
    th.transform(m)
    parts.append(th)
    wrist = poly([(-0.2, 0.36), (0.2, 0.36), (0.15, 0.7), (-0.15, 0.7)])
    parts.append(wrist)
    out = parts[0]
    for q in parts[1:]:
        out = skia.Op(out, q, skia.PathOp.kUnion_PathOp)
    return out


HAND = _hand()


def draw_hands(c, x, y, s, t, alpha=1.0):
    if alpha <= 0.004 or s <= 0.5:
        return
    soft_circle(c, x, y - s * 0.3, s * 1.5, GOLD, 0.35 * alpha)
    for sd in (-1, 1):
        c.save()
        c.translate(x + sd * s * 0.36, y)
        c.scale(sd * s, s)
        c.rotate(16 + 1.5 * math.sin(t * 1.3))
        c.drawPath(HAND, P(GOLD_B, 0.6 * alpha, stroke=0.05, blur=0.04))
        p = skia.Paint(AntiAlias=True)
        p.setShader(skia.GradientShader.MakeLinear(
            [skia.Point(0, -0.5), skia.Point(0, 0.75)],
            [col("#FFE9B0", 0.55 * alpha), col(GOLD, 0.30 * alpha), col(GOLD, 0.0)], [0, 0.55, 1]))
        c.drawPath(HAND, p)
        c.save()
        c.clipRect(skia.Rect.MakeLTRB(-1, -1, 1, 0.55))
        c.drawPath(HAND, P(GOLD_B, alpha, stroke=0.022))
        c.restore()
        # finger creases
        for fx in (-0.12, 0.0, 0.12):
            c.drawLine(fx, -0.05, fx, 0.02, P(GOLD, 0.6 * alpha, stroke=0.012))
        c.restore()


# ------------------------------------------------------------------ scenes
def s_intro(c, t):  # 0 - 3.0  "Malam ini, dua malam istimewa bertemu"
    e = env(t)
    mx, my, mr = moon_state(t)
    a_out = 1 - prog(t, 2.75, 0.3)
    draw_mandala(c, mx, my, mr * 1.75 * eo(prog(t, 0.1, 1.2)), t * 8, 0.35 * a_out, f=eo(prog(t, 0.1, 2.0)))
    # two lights (Jumaat + Rejab) streak in and meet at the moon on "bertemu"
    if 2.0 <= t < 2.5:
        k = eio(prog(t, 2.0, 0.45))
        for sd, colr in ((-1, EMERALD), (1, GOLD_B)):
            ox = mx + sd * lerp(620, 0, k)
            oy = my + lerp(300, 0, k) * (1 - k) * 1.2
            for j in range(10):
                kk = max(0, k - j * 0.025)
                tx = mx + sd * lerp(620, 0, eio(kk))
                ty = my + lerp(300, 0, eio(kk)) * (1 - eio(kk)) * 1.2
                c.drawCircle(tx, ty, 26 - j * 2, P(colr, 0.12 * (10 - j) / 10, blur=10))
            soft_circle(c, ox, oy, 90, colr, 0.9)
            c.drawCircle(ox, oy, 16, P(WHITE, 1))
    if t >= 2.45:
        rays(c, mx, my, 24, 900 * eo(prog(t, 2.45, 0.5)), t * 30, GOLD_B, 0.55 * decay(t, 2.45, 2.2))
        shockwave(c, mx, my, t, 2.45, 650, GOLD_B, 0.8, 16)
        shockwave(c, mx, my, t, 2.55, 480, EMERALD, 0.7, 10)
    text(c, "MALAM INI", CX, 905 - 30 * (1 - eo(prog(t, 0.05, 0.5))), 50, CREAM, "cinzelb", spacing=14,
         alpha=eo(prog(t, 0.05, 0.5)) * a_out, shadow=1)
    c.drawLine(CX - 260 * eo(prog(t, 0.3, 0.6)), 950, CX + 260 * eo(prog(t, 0.3, 0.6)), 950,
               P(GOLD, 0.8 * a_out, stroke=3))
    gold_text(c, "DUA MALAM", CX, 1040, 132, scale=pop(t, 0.98), alpha=a_out, maxw=980)
    gold_text(c, "ISTIMEWA", CX, 1185, 132, scale=pop(t, 1.6), alpha=a_out, maxw=980, glow=GOLD_B)
    if t >= 2.22:
        text(c, "BERTEMU", CX, 1310, 60, WHITE, "cinzel", spacing=18, scale=pop(t, 2.3, 0.35),
             alpha=a_out, glow=EMERALD, shadow=1)


def s_dua(c, t):  # 3.0 - 6.6  "Iaitu malam Jumaat dan malam 1 Rejab"
    e = env(t)
    k = eio(prog(t, 5.9, 0.45))
    y = 770
    lx, rx = lerp(282, 320, k), lerp(798, 760, k)
    R = 212
    if t >= 5.9:
        c.drawCircle(CX, y, lerp(380, 470, eo(prog(t, 5.9, 0.6))), P(GOLD_B, 0.7 * (1 - 0.5 * prog(t, 5.9, 0.6)),
                                                                     stroke=4))
        soft_circle(c, CX, y, 560, GOLD, 0.35 * eo(prog(t, 5.9, 0.4)))
    for x, t0, key, colr, label, sub in ((lx, 3.7, "jumuah", EMERALD, "MALAM JUMAAT", "Khamis malam"),
                                         (rx, 4.94, "rejab", GOLD, "MALAM 1 REJAB", "1448 Hijrah")):
        s = pop(t, t0, 0.5)
        if s <= 0:
            continue
        rays(c, x, y, 16, R * 1.9 * s, t * 14 * (1 if x < CX else -1), colr, 0.35 + 0.15 * e)
        medallion(c, x, y, R * s, t, 1.0, t * 6 * (1 if x < CX else -1))
        shockwave(c, x, y, t, t0, 320, colr, 0.6, 10)
        if key == "rejab":
            gold_text(c, "1", x, y - 70 * s, 120 * s, glow=None)
            draw_ar(c, key, x, y + 48 * s, 200 * s, GOLD_B, glow=GOLD)
        else:
            draw_ar(c, key, x, y + 6 * s, 290 * s, GOLD_B, glow=EMERALD)
        la = eo(prog(t, t0 + 0.12, 0.35))
        lx0 = 282 if key == "jumuah" else 798
        text(c, label, lx0, y + R + 62, 46, WHITE, "cinzel", stroke=7, shadow=1, alpha=la, maxw=440)
        text(c, sub, lx0, y + R + 116, 32, "#BFD3EE", "bold", alpha=la * 0.95)
    # "&" between them
    s = pop(t, 4.64, 0.35) * (1 - eo(prog(t, 5.9, 0.3)))
    if s > 0:
        medallion(c, CX, y, 48 * s, t, 1.0, 22.5, glow_a=0.3)
        text(c, "&", CX, y + 3, 52 * s, GOLD_B, "cinzel")
    # banner
    s = pop(t, 5.95, 0.45)
    if s > 0:
        c.save()
        c.translate(CX, 1205)
        c.scale(s, s)
        w = 640
        rrect(c, -w / 2, -48 + 8, w, 96, 48, P("#000000", 0.45, blur=14))
        pb = skia.Paint(AntiAlias=True)
        pb.setShader(skia.GradientShader.MakeLinear([skia.Point(0, -48), skia.Point(0, 48)],
                                                    [col(GOLD_B), col(GOLD), col(GOLD_D)]))
        rrect(c, -w / 2, -48, w, 96, 48, pb)
        text(c, "BERTEMU MALAM INI", 0, 2, 46, INK, "cinzel")
        c.restore()
        for i in range(10):
            a = math.radians(i * 36 + t * 40)
            d = 360 + 60 * prog(t, 5.95, 1.0)
            sparkle(c, CX + math.cos(a) * d, 1205 + math.sin(a) * 90, 14, GOLD_B,
                    (1 - prog(t, 5.95, 1.2)), t * 90)


LIST = ["Malam Jumaat", "Malam Aidiladha", "Malam Aidilfitri", "Malam Pertama Rejab", "Malam Nisfu Syaaban"]
HL = (0, 3)


def draw_book(c, x, y, s, t, alpha):
    if alpha <= 0.004 or s <= 0.01:
        return
    w, h = 300 * s, 210 * s
    rays(c, x, y - 40 * s, 18, 520 * s, t * 10, GOLD_B, 0.35 * alpha)
    soft_circle(c, x, y - 30 * s, 330 * s, GOLD, 0.35 * alpha)
    for sd in (-1, 1):
        pg = skia.Path().moveTo(x, y - h * 0.42)
        pg.cubicTo(x + sd * w * 0.35, y - h * 0.62, x + sd * w * 0.7, y - h * 0.55, x + sd * w, y - h * 0.5)
        pg.lineTo(x + sd * w, y + h * 0.5)
        pg.cubicTo(x + sd * w * 0.7, y + h * 0.45, x + sd * w * 0.35, y + h * 0.42, x, y + h * 0.58)
        pg.close()
        c.drawPath(pg, P("#000000", 0.5 * alpha, blur=14 * s))
        p = skia.Paint(AntiAlias=True)
        p.setShader(skia.GradientShader.MakeLinear(
            [skia.Point(x, y), skia.Point(x + sd * w, y)], [col("#D9C08A", alpha), col("#FFF4D6", alpha)]))
        c.drawPath(pg, p)
        c.drawPath(pg, P(GOLD_D, alpha, stroke=4 * s))
        for j in range(6):
            yy = y - h * 0.3 + j * h * 0.13
            x0 = x + sd * w * 0.14
            x1 = x + sd * w * 0.86
            c.drawLine(x0, yy + 6 * s, x1, yy, P("#8A6A33", 0.45 * alpha, stroke=4 * s))
    # book cover edge
    c.drawLine(x, y - h * 0.42, x, y + h * 0.58, P(GOLD_D, alpha, stroke=6 * s))
    # the title, Arabic-style on the right-hand page
    rrect(c, x + w * 0.16, y - h * 0.36, w * 0.68, h * 0.62, 10 * s, P("#FFF8E6", 0.95 * alpha))
    rrect(c, x + w * 0.16, y - h * 0.36, w * 0.68, h * 0.62, 10 * s, P(GOLD_D, alpha, stroke=3 * s))
    draw_ar(c, "umm", x + w * 0.5, y - h * 0.05, w * 0.42, "#5A3A12", alpha=alpha)


def s_ilmu(c, t):  # 6.6 - 12.45  "Kedua-duanya disebut oleh Imam asy-Syafi'i ... mustajabnya doa"
    e = env(t)
    # header
    hs = pop(t, 8.16, 0.45)
    text(c, "DISEBUT OLEH", CX, 290, 34, "#BFD3EE", "bold", spacing=8, alpha=eo(prog(t, 7.36, 0.4)))
    gold_text(c, "IMAM ASY-SYAFI'I", CX, 360, 82, scale=hs, maxw=960)
    text(c, "rahimahullah  ·  150H – 204H", CX, 432, 30, CREAM, "bold", alpha=eo(prog(t, 8.4, 0.4)) * 0.9)
    # kitab Al-Umm
    bs = eo(prog(t, 6.9, 0.6))
    by = 640
    draw_book(c, CX, by, 1.05 * bs, t, bs)
    text(c, "KITAB AL-UMM", CX, by + 160, 36, GOLD_B, "cinzel", spacing=6, alpha=eo(prog(t, 7.5, 0.4)),
         stroke=6, shadow=1)
    # the five nights
    ha = eo(prog(t, 9.1, 0.35))
    text(c, "5 MALAM DOA MUSTAJAB", CX, 865, 44, WHITE, "cinzel", alpha=ha, stroke=6, shadow=1, maxw=900)
    for sd in (-1, 1):
        c.drawLine(CX + sd * 60, 905, CX + sd * (60 + 330 * ha), 905, P(GOLD, 0.8 * ha, stroke=3))
    c.drawPath(star8(CX, 905, 14 * ha, 0), P(GOLD_B, ha))
    for i, name in enumerate(LIST):
        t0 = 9.3 + i * 0.13
        k = eo(prog(t, t0, 0.35))
        if k <= 0:
            continue
        y = 975 + i * 74
        hl = i in HL
        flash = decay(t, 10.98, 3) if hl else 0
        on = eo(prog(t, 10.98, 0.3)) if hl else 0
        x = CX - 60 * (1 - k)
        w, h = 800, 62
        c.save()
        c.translate(x, y)
        if hl:
            c.scale(1 + 0.05 * on + 0.04 * flash, 1 + 0.05 * on + 0.04 * flash)
        if hl:
            soft_circle(c, 0, 0, 460, GOLD, 0.25 * on + 0.3 * flash)
            pb = skia.Paint(AntiAlias=True)
            pb.setShader(skia.GradientShader.MakeLinear([skia.Point(0, -h / 2), skia.Point(0, h / 2)],
                                                        [col(GOLD_B, k), col(GOLD, k), col(GOLD_D, k)]))
            rrect(c, -w / 2, -h / 2, w, h, h / 2, pb)
            fg = INK
        else:
            rrect(c, -w / 2, -h / 2, w, h, h / 2, P("#0C1C40", 0.75 * k))
            rrect(c, -w / 2, -h / 2, w, h, h / 2, P(GOLD, 0.35 * k, stroke=2))
            fg = "#C9D6EA" if t < 10.98 else "#8C9CB8"
        c.drawPath(star8(-w / 2 + 40, 0, 24, 0), P(INK if hl else GOLD, k * (0.9 if hl else 0.6)))
        text(c, str(i + 1), -w / 2 + 40, 1, 24, GOLD_B if hl else INK, "black", alpha=k)
        text(c, name, -w / 2 + 84, 1, 36, fg, "xb", alpha=k, align="l")
        if hl and on > 0:
            pill_w = 210
            s2 = pop(t, 10.98 + 0.08 * (i == 3), 0.35)
            c.save()
            c.translate(w / 2 - pill_w / 2 - 12, 0)
            c.scale(s2, s2)
            rrect(c, -pill_w / 2, -22, pill_w, 44, 22, P(INK))
            text(c, "MALAM INI", 0, 1, 26, GOLD_B, "black")
            c.restore()
        c.restore()
        if hl and t >= 10.98:
            for j in range(5):
                sparkle(c, x - w / 2 + 120 + j * 150, y - 40 - 30 * prog(t, 10.98 + j * 0.05, 0.8),
                        16 * (1 - prog(t, 10.98 + j * 0.05, 0.8)), WHITE, 0.9, t * 80)
    text(c, "Rujukan: Kitab Al-Umm, Imam asy-Syafi'i", CX, 1335, 27, "#AFC2D8", "bold",
         alpha=0.85 * eo(prog(t, 9.6, 0.5)))


def s_doa(c, t):  # 12.45 - 27.3  hands + the ring of seven wishes
    e = env(t)
    # header
    a1 = eo(prog(t, 12.54, 0.35)) * (1 - prog(t, 14.55, 0.25))
    gold_text(c, "AMBIL PELUANG", CX, 300, 76, scale=0.9 + 0.1 * eo(prog(t, 12.54, 0.35)), alpha=a1, maxw=820)
    text(c, "UNTUK BERDOA", CX, 380, 40, CREAM, "cinzelb", spacing=10, alpha=a1 * eo(prog(t, 13.6, 0.3)),
         shadow=1)
    a2 = eo(prog(t, 14.6, 0.35)) * (1 - prog(t, 27.0, 0.3))
    text(c, "DOA MALAM INI", CX, 286, 40, CREAM, "cinzelb", spacing=12, alpha=a2, shadow=1, glow=GOLD)
    # hands: big first, then they sit in the middle of the ring
    hk = eio(prog(t, 14.45, 0.5))
    hs = lerp(360, 165, hk) * eo(prog(t, 12.5, 0.6))
    hy = lerp(900, RING_C[1] + 30, hk) + 80 * (1 - eo(prog(t, 12.5, 0.6)))
    ha = 1 - prog(t, 27.05, 0.3)
    if t >= 13.82:  # light from the sky on "berdoa"
        k = eo(prog(t, 13.82, 0.5))
        bw = lerp(260, 150, hk)
        pb = skia.Paint(AntiAlias=True)
        pb.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, hy)],
                                                    [col(GOLD_B, 0), col(GOLD_B, 0.28 * k * ha)]))
        c.drawPath(poly([(CX - bw * 0.3, 0), (CX + bw * 0.3, 0), (CX + bw, hy), (CX - bw, hy)]), pb)
    draw_hands(c, CX, hy, hs, t, ha)
    # ring guide
    ra = eo(prog(t, 14.5, 0.6)) * ha
    if ra > 0:
        c.drawCircle(RING_C[0], RING_C[1], RING_R, P(GOLD, 0.35 * ra, stroke=3))
        c.drawCircle(RING_C[0], RING_C[1], RING_R + 16, P(GOLD, 0.15 * ra, stroke=1.5))
        draw_mandala(c, RING_C[0], RING_C[1], RING_R - 110, -t * 6, 0.18 * ra, glow=False, width=2)
        for i in range(7):
            x, y = slot_pos(i)
            c.drawCircle(x, y, SLOT_R * 0.55, P(GOLD, 0.25 * ra, stroke=2))
    # amin: badges spiral into the centre
    sp = eio(prog(t, 26.95, 0.45))
    featured = None
    for i in range(len(DOA)):
        s, fly = doa_times(i)
        if t < s:
            continue
        sx, sy = slot_pos(i)
        if t < fly:
            featured = i
            continue
        k = eio(prog(t, fly, 0.4))
        x = lerp(CX, sx, k)
        y = lerp(RING_C[1] - 20, sy, k)
        r = lerp(170, SLOT_R, k) * (1 + 0.04 * math.sin(t * 3 + i))
        if sp > 0:
            ang = math.atan2(y - RING_C[1], x - RING_C[0]) + sp * 2.2
            d = math.hypot(x - RING_C[0], y - RING_C[1]) * (1 - sp)
            x, y = RING_C[0] + math.cos(ang) * d, RING_C[1] + math.sin(ang) * d
            r *= 1 - sp
        draw_badge(c, i, x, y, r, t, 1.0, label_size=lerp(52, 28, k) if sp < 0.2 else None,
                   above=k > 0.5 and sy < RING_C[1] - 100)
    if featured is not None:
        i = featured
        s, fly = doa_times(i)
        sc = pop(t, s, 0.45)
        soft_circle(c, CX, RING_C[1], 430, "#040A1C", 0.85 * eo(prog(t, s, 0.25)))
        rays(c, CX, RING_C[1] - 20, 20, 520 * sc, t * 20, GOLD_B, 0.4 + 0.2 * e)
        shockwave(c, CX, RING_C[1] - 20, t, s, 420, GOLD_B, 0.6, 12)
        draw_badge(c, i, CX, RING_C[1] - 20, 170 * sc, t, 1.0, rot=22.5 * (1 - eo(prog(t, s, 0.6))))
        la = eo(prog(t, s + 0.08, 0.3))
        gold_text(c, DOA[i][1], CX, RING_C[1] + 225, 84, scale=0.85 + 0.15 * la, alpha=la, maxw=800)
        text(c, DOA[i][2].upper(), CX, RING_C[1] - 245, 34, CREAM, "bold", spacing=8, alpha=la, shadow=1,
             glow=GOLD)
    # dosa diampunkan: dark specks lift away and turn to light
    if 25.0 <= t < 27.3:
        rng = np.random.default_rng(3)
        for j in range(46):
            ang = rng.uniform(0, 6.28)
            d0 = rng.uniform(150, 520)
            sp0 = rng.uniform(0.6, 1.4)
            k = prog(t, 25.4 + rng.uniform(0, 0.4), 1.4 * sp0)
            x = RING_C[0] + math.cos(ang) * d0
            y = RING_C[1] + math.sin(ang) * d0 - 520 * eo(k)
            a = prog(t, 25.0, 0.3) * (1 - prog(t, 26.6, 0.6))
            colr = tuple(int(lerp(a_, b_, clamp(k * 2))) for a_, b_ in zip(hx("#1A1A24"), hx("#FFF3C8")))
            c.drawCircle(x, y, 7 + 4 * (1 - k), P(colr, a))
            if k > 0.4:
                c.drawCircle(x, y, 14, P(GOLD_B, 0.3 * a, blur=8))
    if sp > 0:
        soft_circle(c, RING_C[0], RING_C[1], 300 * sp, WHITE, 0.6 * sp)


def s_amin(c, t):  # 27.3 - end  "Amin Ya Rabbal 'Alamin"
    e = env(t)
    cy = 760
    k = eo(prog(t, 27.35, 0.7))
    rays(c, CX, cy, 28, 1100 * k, t * 12, GOLD_B, 0.25 + 0.15 * e)
    soft_circle(c, CX, cy, 560, "#040A1C", 0.7 * k)
    draw_mandala(c, CX, cy, 470 * k, t * 7, 0.6, f=eo(prog(t, 27.35, 1.6)), width=3.5)
    draw_mandala(c, CX, cy, 300 * k, -t * 11, 0.28, f=eo(prog(t, 27.5, 1.4)), width=2.5, colr=GOLD_B)
    shockwave(c, CX, cy, t, 27.42, 700, GOLD_B, 0.9, 18)
    # reveal the Arabic right-to-left with the spoken words
    rv = 0.0
    for t0, t1, f0, f1 in ((27.4, 28.0, 0.0, 0.27), (28.02, 28.34, 0.27, 0.40), (28.36, 28.84, 0.40, 0.62),
                           (28.84, 29.35, 0.62, 1.0)):
        if t >= t0:
            rv = lerp(f0, f1, eo(prog(t, t0, t1 - t0)))
    draw_ar(c, "amin", CX, cy - 10, 900, GOLD_B, glow=GOLD, reveal=rv)
    xs = CX
    words = [("AMIN", 27.4), ("YA", 28.02), ("RABBAL", 28.36), ("'ALAMIN", 28.84)]
    f = font("cinzel", 62)
    gap = 26
    ws = [f.measureText(w) for w, _ in words]
    total = sum(ws) + gap * 3
    x = CX - total / 2
    for (w, t0), wd in zip(words, ws):
        gold_text(c, w, x + wd / 2, 980, 62, scale=pop(t, t0, 0.35), glow=GOLD)
        x += wd + gap
    a = eo(prog(t, 29.5, 0.5))
    c.drawLine(CX - 300 * a, 1065, CX + 300 * a, 1065, P(GOLD, 0.8 * a, stroke=3))
    c.drawPath(star8(CX, 1065, 14 * a), P(GOLD_B, a))
    text(c, "Kongsikan — moga menjadi amal jariah", CX, 1135, 36, CREAM, "bold", alpha=a, shadow=1)
    s = pop(t, 29.75, 0.45)
    if s > 0:
        c.save()
        c.translate(CX, 1235)
        c.scale(s, s)
        w = 620
        rrect(c, -w / 2, -40, w, 80, 40, P("#0C1C40", 0.9))
        rrect(c, -w / 2, -40, w, 80, 40, P(GOLD, 0.9, stroke=3))
        text(c, "MALAM JUMAAT  ·  1 REJAB 1448H", 0, 2, 32, GOLD_B, "cinzel", maxw=w - 50)
        c.restore()


SCENES = [(0.0, 3.0, s_intro), (3.0, 6.6, s_dua), (6.6, 12.45, s_ilmu), (12.45, 27.3, s_doa),
          (27.3, DUR + 1, s_amin)]
XF = 0.3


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
        c.translate(CX, H * 0.42)
        c.scale(sc, sc)
        c.translate(-CX, -H * 0.42)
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
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    c.clear(skia.ColorBLACK)
    draw_frame(c, int(round(t * FPS)))
    surf.flushAndSubmit()
    Image.fromarray(buf[..., :3].copy()).save(path)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        still(float(sys.argv[2]), sys.argv[3])
        return
    tmp = os.path.join(OUT, "_parts")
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
                    os.path.join(OUT, "_video_only.mp4")], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", os.path.join(OUT, "_video_only.mp4"))


if __name__ == "__main__":
    main()
