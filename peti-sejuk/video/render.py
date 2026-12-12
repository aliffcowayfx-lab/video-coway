#!/usr/bin/env python3
"""Render the Coway Side-by-Side 715L refrigerator video (1080x1920, 30 fps), frame by frame,
synced to the voiceover's word timings.

    python3 video/render.py                      # full render -> output/_video_only.mp4
    python3 video/render.py --still 26.9 a.png   # one frame, for checking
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
REPO = os.path.dirname(HERE)          # peti-sejuk/
ROOT = os.path.dirname(REPO)          # repository root (shared fonts)
W, H, FPS = 1080, 1920, 30
DUR = 48.5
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
ICE, GREEN, ORANGE, STINK = "#8FE3FF", "#5BE37D", "#FF9A2E", "#9BD94A"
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
TF = {k: skia.Typeface.MakeFromFile(os.path.join(ROOT, "video", "fonts", v)) for k, v in FONT_FILES.items()}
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
_src = Image.open(os.path.join(REPO, "assets", "peti-sejuk-coway.png")).convert("RGBA")
_src = _src.crop(_src.getbbox())
_src = _src.resize((_src.width * 2, _src.height * 2), Image.LANCZOS)
FRIDGE = skia.Image.fromarray(np.asarray(_src).copy(), colorType=skia.kRGBA_8888_ColorType)
FR_AR = FRIDGE.width() / FRIDGE.height()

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
        if out:
            s = max(s, out[-1][1])
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)
CAPTION_END = 41.6  # from here the CTA graphics carry the words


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


def draw_fridge(c, x, y, h, alpha=1.0, glow=ICE, glow_a=0.55, rim=0.9, shine=None, fill=0.0, rot=0):
    """Product photo centred on (x, y), h tall. shine: 0..1 sweep of a light band;
    fill: 0..1 ice-blue level rising inside the silhouette (capacity)."""
    if alpha <= 0.004 or h <= 1:
        return
    w = h * FR_AR
    if glow:
        soft_circle(c, x, y, h * 0.72, glow, glow_a * alpha)
    c.drawOval(skia.Rect.MakeXYWH(x - w * 0.55, y + h * 0.46, w * 1.1, h * 0.07), P("#000000", 0.55 * alpha, blur=20))
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    r = skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h)
    if rim > 0:
        rp = skia.Paint(AntiAlias=True)
        rp.setImageFilter(skia.ImageFilters.DropShadowOnly(0, 0, h * 0.012, h * 0.012, col(ICE, rim * alpha), None))
        c.drawImageRect(FRIDGE, r, SAMP, rp)
        rp.setImageFilter(skia.ImageFilters.DropShadowOnly(0, 0, h * 0.04, h * 0.04, col(ICE, 0.6 * rim * alpha), None))
        c.drawImageRect(FRIDGE, r, SAMP, rp)
    c.saveLayer(r.makeOutset(4, 4), None)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(alpha)
    c.drawImageRect(FRIDGE, r, SAMP, p)
    if fill > 0:
        fp = skia.Paint(AntiAlias=True)
        fp.setBlendMode(skia.BlendMode.kSrcATop)
        top = h / 2 - h * fill
        fp.setShader(skia.GradientShader.MakeLinear([skia.Point(0, top), skia.Point(0, h / 2)],
                                                    [col(ICE, 0.42 * alpha), col(TEAL, 0.22 * alpha)]))
        c.drawRect(skia.Rect.MakeLTRB(-w / 2, top, w / 2, h / 2), fp)
        c.drawRect(skia.Rect.MakeLTRB(-w / 2, top - 4, w / 2, top + 4), _blend(P(WHITE, 0.9 * alpha)))
    if shine is not None and 0 < shine < 1:
        sx = -w * 0.9 + shine * w * 1.8
        sp = skia.Paint(AntiAlias=True)
        sp.setBlendMode(skia.BlendMode.kSrcATop)
        sp.setShader(skia.GradientShader.MakeLinear(
            [skia.Point(sx - 120, 0), skia.Point(sx + 120, 0)],
            [col(WHITE, 0), col(WHITE, 0.55 * alpha), col(WHITE, 0)]))
        c.save()
        c.skew(-0.35, 0)
        c.drawRect(skia.Rect.MakeXYWH(sx - 120 + h * 0.18, -h / 2, 240, h), sp)
        c.restore()
    c.restore()
    c.restore()


def _blend(p):
    p.setBlendMode(skia.BlendMode.kSrcATop)
    return p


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
    (0.0, "#0A3A55", "#020F1C", "#8FE3FF"),
    (3.3, "#0B4A5E", "#01131C", "#19D3C5"),
    (11.7, "#0D3B2E", "#02120C", "#5BE37D"),
    (18.26, "#13284F", "#040A1A", "#7FA7FF"),
    (23.54, "#123A48", "#03111A", "#9BD94A"),
    (29.48, "#0A3A55", "#020F1C", "#8FE3FF"),
    (33.76, "#3A1430", "#10040C", "#FF7A9A"),
    (39.4, "#0B4A5E", "#01131C", "#19D3C5"),
    (41.64, "#3E2A08", "#120B02", "#FFD23F"),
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


FLASHES = [0.78, 3.78, 5.72, 26.46, 41.64, 44.74]
IMPACTS = [(0.78, 26), (3.78, 22), (5.72, 28), (8.14, 16), (11.96, 18), (28.6, 24), (35.28, 18), (40.18, 16),
           (41.64, 30), (44.74, 20)]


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
def sticker(c, x, y, label, bg, fg, s, rot=0, size=58, icon=None):
    if s <= 0.003:
        return
    w = tw(label, size, "anton") + 70 + (70 if icon else 0)
    h = size * 1.6
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    rrect(c, -w / 2, -h / 2 + 10, w, h, h / 2, P("#000000", 0.45, blur=12))
    rrect(c, -w / 2, -h / 2, w, h, h / 2, P(bg))
    rrect(c, -w / 2 + 6, -h / 2 + 6, w - 12, h - 12, h / 2 - 6, P(WHITE, 0.55, stroke=4))
    ox = 0
    if icon == "coin":
        coin(c, -w / 2 + 70, 0, size * 0.48)
        ox = 35
    elif icon == "drop":
        drop(c, -w / 2 + 70, 4, size * 0.42, WHITE)
        ox = 35
    text(c, label, ox, 0, size, fg, "anton")
    c.restore()


def drop(c, x, y, r, colr, a=1.0):
    p = skia.Path()
    p.moveTo(x, y - r * 1.9)
    p.cubicTo(x + r * 0.4, y - r * 1.1, x + r, y - r * 0.5, x + r, y + r * 0.1)
    p.cubicTo(x + r, y + r * 0.7, x + r * 0.5, y + r, x, y + r)
    p.cubicTo(x - r * 0.5, y + r, x - r, y + r * 0.7, x - r, y + r * 0.1)
    p.cubicTo(x - r, y - r * 0.5, x - r * 0.4, y - r * 1.1, x, y - r * 1.9)
    c.drawPath(p, P(colr, a))


def burst(c, x, y, r, n, colr, rot=0):
    p = skia.Path()
    for i in range(n * 2):
        a = math.radians(rot + i * 180 / n)
        rr = r if i % 2 == 0 else r * 0.82
        px, py = x + math.cos(a) * rr, y + math.sin(a) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    c.drawPath(p, P(colr))


def count(t, t0, d, v0, v1):
    return v0 + (v1 - v0) * eo(prog(t, t0, d))


def icount(t, t0, d, v1):
    return int(round(count(t, t0, d, 0, v1)))


def s_hook(c, t):  # 0 - 3.3  "Nak peti sejuk besar yang jimat dan mudah dijaga?"
    e = env(t)
    rays(c, CX, 820, 18, 1300, t * 22, ICE, 0.22 * eo(prog(t, 0, 0.3)))
    if t >= 0.78:
        c.drawCircle(CX, 820, 150 + eo(prog(t, 0.78, 0.7)) * 900, P(ICE, 0.8 * (1 - prog(t, 0.78, 0.7)), stroke=16))
    grow = 0.82 + 0.18 * eob(prog(t, 0.78, 0.4))  # "besar": the fridge grows
    draw_fridge(c, CX, 840, 860 * pop(t, 0.32, 0.45) * grow, glow_a=0.45 + 0.3 * e, shine=prog(t, 1.0, 0.8))
    text(c, "NAK PETI SEJUK", CX, 230, 78, WHITE, "black", stroke=12, shadow=1, scale=pop(t, 0.0, 0.35))
    text(c, "BESAR?", CX, 365, 200, YELLOW, "anton", stroke=16, shadow=1, scale=pop(t, 0.78, 0.4), glow=GOLD)
    sticker(c, 245, 700, "JIMAT", GREEN, INK, pop(t, 1.44, 0.4), rot=-9, size=70, icon="coin")
    sticker(c, 790, 1010, "MUDAH DIJAGA", TEAL, INK, pop(t, 2.02, 0.4), rot=7, size=58)
    for i in range(6):
        k = prog(t, 2.34 + i * 0.05, 0.7)
        if 0 < k < 1:
            ang = i * 60 + 20
            sparkle(c, 790 + math.cos(math.radians(ang)) * 260 * eo(k), 1010 + math.sin(math.radians(ang)) * 150 * eo(k),
                    14, WHITE, 1 - k)


def s_reveal(c, t):  # 3.3 - 7.4  "Kenali, Coway Side-by-Side Refrigerator 715 liter"
    e = env(t)
    rays(c, CX, 860, 22, 1300, t * 18, TEAL, 0.25 + 0.15 * e)
    up = eo(prog(t, 3.3, 0.6))
    draw_fridge(c, CX, 880 + (1 - up) * 500, 780, alpha=up, glow=TEAL, glow_a=0.5 + 0.3 * e,
                shine=prog(t, 3.8, 0.9))
    text(c, "KENALI", CX, 190, 56, "#BFE9E5", "black", scale=pop(t, 3.36, 0.3))
    s = pop(t, 3.78, 0.4)
    if s > 0:
        c.save()
        c.translate(CX, 285)
        c.scale(s, s)
        rrect(c, -170, -46, 340, 92, 46, P(WHITE))
        text(c, "COWAY", 0, 0, 62, INK, "black")
        c.restore()
    text(c, "SIDE-BY-SIDE", CX, 405, 128, YELLOW, "anton", stroke=14, shadow=1, scale=pop(t, 4.14, 0.4), glow=GOLD)
    # 715L badge
    s = pop(t, 5.72, 0.45)
    if s > 0:
        c.save()
        c.translate(820, 690)
        c.rotate(12 + math.sin(t * 3) * 3)
        c.scale(s, s)
        c.drawCircle(0, 10, 170, P("#000000", 0.4, blur=16))
        burst(c, 0, 0, 175, 18, RED, rot=t * 20)
        c.drawCircle(0, 0, 138, P(WHITE, 0.9, stroke=5))
        text(c, f"{icount(t, 5.72, 0.9, 715)}", 0, -18, 118, WHITE, "anton")
        text(c, "LITER", 0, 72, 46, YELLOW, "black")
        c.restore()


def s_capacity(c, t):  # 7.4 - 11.7  "Kapasiti 715 liter, muat untuk satu keluarga"
    e = env(t)
    fx = 300
    draw_fridge(c, fx, 670, 700, glow=ICE, glow_a=0.45 + 0.25 * e, fill=0.95 * eio(prog(t, 7.6, 2.0)))
    x = 765
    text(c, "KAPASITI", x, 400, 76, WHITE, "black", stroke=10, shadow=1, scale=pop(t, 7.4, 0.35))
    text(c, f"{icount(t, 8.14, 0.9, 715)}", x, 590, 250, YELLOW, "anton", stroke=16, shadow=1,
         scale=pop(t, 8.14, 0.4) * (1 + 0.06 * decay(t, 9.04, 7)), glow=GOLD)
    text(c, "LITER", x, 780, 110, ICE, "anton", stroke=12, shadow=1, scale=pop(t, 9.1, 0.35))
    # family
    fam = [(1.25, "#3FA7D6"), (1.25, PINK), (0.95, YELLOW), (0.8, GREEN)]
    s0 = pop(t, 10.56, 0.4)
    if s0 > 0:
        rrect(c, CX - 400, 1050, 800, 220, 60, P("#000000", 0.45 * min(1, s0)))
        rrect(c, CX - 400, 1050, 800, 220, 60, P(ICE, 0.6 * min(1, s0), stroke=4))
    for i, (sz, cc) in enumerate(fam):
        s = pop(t, 10.56 + i * 0.12, 0.4)
        if s <= 0:
            continue
        px = CX - 255 + i * 170
        bob = math.sin(t * 6 + i) * 6
        icon_person(c, px, 1205 + bob - (1 - s) * 40, sz * s, cc)
    if t >= 10.92:
        c.drawPath(heart_path(CX + 340, 1060, 46 * pop(t, 10.92, 0.4)), P(PINK))


ZONES = [  # (x, y, w, h) inside a 720 x 900 cabinet, origin top-left; 0-2 freezer, 3-5 fridge
    (24, 24, 300, 270), (24, 306, 300, 270), (24, 588, 300, 288),
    (348, 24, 348, 270), (348, 306, 348, 270), (348, 588, 348, 288),
]


def produce(c, kind, x, y, s, rot=0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    if kind == "carrot":
        p = skia.Path().moveTo(-18, -40).lineTo(18, -40).lineTo(0, 46).close()
        c.drawPath(p, P(ORANGE))
        for a in (-25, 0, 25):
            c.save()
            c.translate(0, -42)
            c.rotate(a)
            c.drawOval(skia.Rect.MakeXYWH(-7, -34, 14, 34), P(GREEN))
            c.restore()
    elif kind == "apple":
        c.drawCircle(-12, 6, 30, P(RED))
        c.drawCircle(12, 6, 30, P(RED))
        c.drawCircle(-14, -4, 9, P(WHITE, 0.35))
        c.drawLine(0, -22, 4, -40, P("#7A4A20", stroke=6))
        c.drawOval(skia.Rect.MakeXYWH(6, -46, 22, 12), P(GREEN))
    elif kind == "orange":
        c.drawCircle(0, 0, 34, P(ORANGE))
        c.drawCircle(-10, -10, 9, P(WHITE, 0.35))
        c.drawOval(skia.Rect.MakeXYWH(-4, -44, 20, 12), P(GREEN))
    elif kind == "leaf":
        for dx, dy, r in ((-18, 6, 26), (16, 6, 26), (0, -12, 28)):
            c.drawCircle(dx, dy, r, P(GREEN))
        c.drawCircle(0, 4, 18, P("#9BF0A8"))
    elif kind == "broc":
        c.drawRect(skia.Rect.MakeXYWH(-8, 0, 16, 40), P("#8BD47A"))
        for dx, dy in ((-18, -6), (18, -6), (0, -20), (-6, 4), (8, 2)):
            c.drawCircle(dx, dy, 18, P("#2FA84F"))
    c.restore()


def zone_items(c, i, x, y, w, h, a):
    if a <= 0.01:
        return
    if i < 3:  # freezer: ice blocks
        for k in range(3):
            bx = x + 40 + k * (w - 80) / 2.6
            rrect(c, bx, y + h - 100, 70, 70, 12, P(ICE, 0.75 * a))
            rrect(c, bx + 12, y + h - 88, 22, 14, 6, P(WHITE, 0.7 * a))
        sparkle(c, x + w - 50, y + 50, 16, WHITE, 0.8 * a, rot=30)
    elif i < 5:  # fridge shelves: bottles and boxes
        cols = [YELLOW, "#7FA7FF", PINK, WHITE]
        for k in range(4):
            bx = x + 30 + k * (w - 60) / 4
            hh = 110 + (k % 2) * 40
            rrect(c, bx, y + h - 20 - hh, 56, hh, 16, P(cols[(k + i) % 4], 0.85 * a))
            rrect(c, bx + 16, y + h - 34 - hh, 24, 22, 6, P(cols[(k + i) % 4], 0.85 * a))


def s_zones(c, t):  # 11.7 - 18.26  "Ada 6 zone storan dengan petak kawalan kelembapan. Jadi sayur dan buah ..."
    e = env(t)
    ox, oy, cw, ch = CX - 360, 330, 720, 900
    s = eob(prog(t, 11.7, 0.45))
    c.save()
    c.translate(CX, oy + ch / 2)
    c.scale(0.6 + 0.4 * s, 0.6 + 0.4 * s)
    c.translate(-CX, -(oy + ch / 2))
    soft_circle(c, CX, oy + ch / 2, 700, GREEN, 0.25 + 0.2 * e)
    rrect(c, ox - 6, oy + 14, cw + 12, ch, 40, P("#000000", 0.5, blur=20))
    rrect(c, ox, oy, cw, ch, 40, P("#1A1D22"))
    rrect(c, ox, oy, cw, ch, 40, P(ICE, 0.7, stroke=5))
    c.drawLine(ox + 336, oy + 10, ox + 336, oy + ch - 10, P("#2C3036", stroke=14))
    for i, (zx, zy, zw, zh) in enumerate(ZONES):
        x, y = ox + zx, oy + zy
        on = prog(t, 11.96 + i * 0.13, 0.25)
        crisp = i == 5
        hum = prog(t, 13.3, 0.3) if crisp else 0
        base = mix("#0E2A38", "#14455A", on) if not crisp else mix(mix("#0E2A38", "#14455A", on), "#145A3A", hum)
        rrect(c, x, y, zw, zh, 22, P(base))
        rrect(c, x, y, zw, zh, 22, P(GREEN if crisp and hum > 0 else ICE, 0.25 + 0.6 * on, stroke=4))
        if on > 0 and t < 11.96 + i * 0.13 + 0.6:
            rrect(c, x, y, zw, zh, 22, P(WHITE, 0.35 * (1 - prog(t, 11.96 + i * 0.13, 0.6))))
        zone_items(c, i, x, y, zw, zh, on)
        ns = pop(t, 11.96 + i * 0.13, 0.35)
        if ns > 0:
            c.drawCircle(x + 46, y + 46, 30 * ns, P(YELLOW))
            text(c, str(i + 1), x + 46, y + 47, 40 * ns, INK, "anton")
    # crisper: humidity drops, then produce flies in and lines up
    zx, zy, zw, zh = ZONES[5]
    x, y = ox + zx, oy + zy
    if t >= 13.3:
        for k in range(5):
            ph = (t * 0.7 + k / 5) % 1.0
            drop(c, x + 60 + k * 58, y + 80 - ph * 50, 10, ICE, 0.8 * math.sin(math.pi * ph) * prog(t, 13.3, 0.3))
    items = [("carrot", 15.14), ("broc", 15.3), ("leaf", 15.45), ("apple", 15.76), ("orange", 15.9)]
    for k, (kind, t0) in enumerate(items):
        if t < t0:
            continue
        f = eo(prog(t, t0, 0.5))
        rng = np.random.default_rng(10 + k)
        sx, sy = CX + rng.uniform(-500, 500), -100
        mx, my = x + rng.uniform(60, zw - 60), y + zh - rng.uniform(70, 150)  # jumbled
        tx, ty = x + 52 + k * 61, y + zh - 80                                  # tidy row ("tersusun")
        tidy = eio(prog(t, 16.36, 0.45))
        ex, ey = mx + (tx - mx) * tidy, my + (ty - my) * tidy
        px = sx + (ex - sx) * f
        py = sy + (ey - sy) * f - math.sin(math.pi * f) * 250
        rot = (1 - f) * 260 + (1 - tidy) * rng.uniform(-35, 35)
        produce(c, kind, px, py, 0.95 * (1 + 0.04 * math.sin(t * 5 + k) * tidy), rot)
    c.restore()
    text(c, "6 ZON STORAN", CX, 225, 120, YELLOW, "anton", stroke=14, shadow=1, scale=pop(t, 11.96, 0.4), glow=GOLD)
    sticker(c, CX + 150, 860, "KAWALAN KELEMBAPAN", GREEN, INK, pop(t, 13.72, 0.4) * (1 - eo(prog(t, 15.0, 0.25))),
            rot=-4, size=50, icon="drop")
    if t >= 17.56:
        for i in range(10):
            ang = i * 36 + t * 40
            rr = 150 + 40 * math.sin(t * 5 + i)
            sparkle(c, x + zw / 2 + math.cos(math.radians(ang)) * rr, y + zh / 2 + math.sin(math.radians(ang)) * rr * 0.6,
                    16, WHITE, 0.85 * prog(t, 17.56 + i * 0.03, 0.2))
        sticker(c, 790, 1250, "SEGAR!", GREEN, INK, pop(t, 17.56, 0.35), rot=-8, size=74)


def gear(c, x, y, r, teeth, rot, colr):
    p = skia.Path()
    n = teeth * 4
    for i in range(n + 1):
        a = math.radians(rot) + i * 2 * math.pi / n
        rr = r if (i % 4) in (1, 2) else r * 0.8
        px, py = x + math.cos(a) * rr, y + math.sin(a) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    c.drawPath(p, P("#000000", 0.4, blur=12))
    c.drawPath(p, P(colr))
    c.drawCircle(x, y, r * 0.42, P(INK))
    c.drawCircle(x, y, r * 0.42, P(WHITE, 0.6, stroke=6))


def s_inverter(c, t):  # 18.26 - 23.54  "Dengan teknologi double inverter, ... jimat dan operasi lebih senyap"
    e = env(t)
    spin = t * 60 * (1 - 0.6 * prog(t, 22.86, 0.6))
    s1, s2 = pop(t, 18.58, 0.4), pop(t, 19.14, 0.4)
    if s1 > 0:
        soft_circle(c, 430, 600, 330, "#7FA7FF", 0.4 + 0.3 * e)
        c.save(); c.translate(430, 600); c.scale(s1, s1); c.translate(-430, -600)
        gear(c, 430, 600, 190, 12, spin, "#7FA7FF")
        c.restore()
    if s2 > 0:
        c.save(); c.translate(690, 740); c.scale(s2, s2); c.translate(-690, -740)
        gear(c, 690, 740, 140, 9, -spin * 12 / 9 + 10, YELLOW)
        c.restore()
    text(c, "TEKNOLOGI", CX, 200, 62, WHITE, "black", stroke=10, shadow=1, scale=pop(t, 18.58, 0.3))
    text(c, "DOUBLE INVERTER", CX, 320, 128, YELLOW, "anton", stroke=14, shadow=1, scale=pop(t, 19.14, 0.4), glow=GOLD)
    # energy gauge (left)
    gs = pop(t, 20.22, 0.4)
    if gs > 0:
        gx, gy, r = 300, 1130, 170
        c.save(); c.translate(gx, gy); c.scale(gs, gs); c.translate(-gx, -gy)
        rrect(c, gx - 220, gy - 230, 440, 330, 40, P("#000000", 0.45))
        for k, cc in enumerate((GREEN, YELLOW, RED)):
            arc = skia.Path().addArc(skia.Rect.MakeXYWH(gx - r, gy - r, 2 * r, 2 * r), 180 + k * 60 + 2, 56)
            c.drawPath(arc, P(cc, stroke=34, cap=False))
        ang = 180 + 150 - 125 * eio(prog(t, 21.2, 0.7)) + math.sin(t * 9) * 3
        c.drawLine(gx, gy, gx + math.cos(math.radians(ang)) * (r - 30), gy + math.sin(math.radians(ang)) * (r - 30),
                   P(WHITE, stroke=12))
        c.drawCircle(gx, gy, 18, P(WHITE))
        text(c, "JIMAT TENAGA", gx, gy + 55, 46, GREEN, "anton", scale=pop(t, 21.2, 0.35))
        c.restore()
    # speaker (right)
    ss = pop(t, 21.88, 0.4)
    if ss > 0:
        sx, sy = 780, 1110
        c.save(); c.translate(sx, sy); c.scale(ss, ss); c.translate(-sx, -sy)
        rrect(c, sx - 220, sy - 210, 440, 330, 40, P("#000000", 0.45))
        sp = skia.Path().moveTo(sx - 130, sy - 70).lineTo(sx - 90, sy - 70).lineTo(sx - 30, sy - 125) \
            .lineTo(sx - 30, sy + 25).lineTo(sx - 90, sy - 30).lineTo(sx - 130, sy - 30).close()
        c.drawPath(sp, P(WHITE))
        quiet = eio(prog(t, 22.86, 0.4))
        for k in range(3):
            rr = 50 + k * 38
            a = (1 - quiet) * (0.9 - k * 0.2) * (0.6 + 0.4 * math.sin(t * 12 - k))
            arc = skia.Path().addArc(skia.Rect.MakeXYWH(sx - 30 - rr, sy - 50 - rr, 2 * rr, 2 * rr), -40, 80)
            c.drawPath(arc, P(WHITE, a, stroke=12))
        if quiet > 0:
            text(c, "Zz", sx + 80, sy - 90 - 20 * math.sin(t * 3), 60, ICE, "anton", alpha=quiet)
        text(c, "SENYAP", sx, sy + 55, 52, ICE, "anton", scale=pop(t, 22.86, 0.35))
        c.restore()


def fish(c, x, y, s, a=1.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.drawPath(skia.Path().moveTo(90, 0).lineTo(160, -55).lineTo(160, 55).close(), P("#7FB7C9", a))
    c.drawOval(skia.Rect.MakeXYWH(-120, -62, 230, 124), P("#9ED1E0", a))
    c.drawCircle(-70, -14, 13, P(INK, a))
    c.drawLine(-30, -40, -30, 40, P("#7FB7C9", a, stroke=6))
    c.restore()


def stink_line(c, x, y, k, phase, a):
    p = skia.Path()
    for i in range(21):
        u = i / 20
        px = x + math.sin(u * 7 + phase) * 18
        py = y - u * 150 * k
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    c.drawPath(p, P(STINK, a, stroke=10))


def filter_block(c, x, y, w, h, colr, a=1.0):
    rrect(c, x - w / 2, y - h / 2, w, h, 20, P(colr, a))
    c.save()
    c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - w / 2 + 12, y - h / 2 + 12, w - 24, h - 24), 12, 12))
    hr = 22
    for row in range(-4, 5):
        for colm in range(-12, 13):
            hx_ = x + colm * hr * 1.75 + (row % 2) * hr * 0.87
            hy = y + row * hr * 1.5
            p = skia.Path()
            for i in range(7):
                ang = math.radians(30 + i * 60)
                px, py = hx_ + math.cos(ang) * hr * 0.95, hy + math.sin(ang) * hr * 0.95
                p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
            c.drawPath(p, P(INK, 0.45 * a, stroke=4))
    c.restore()


def s_odour(c, t):  # 23.54 - 29.48  "Penapis penyah bau di freezer pula neutralkan sehingga 98.4% bau hanyir"
    e = env(t)
    text(c, "PENAPIS PENYAH BAU", CX, 215, 100, YELLOW, "anton", stroke=14, shadow=1, scale=pop(t, 23.54, 0.4), glow=GOLD)
    fs = pop(t, 23.8, 0.4)
    if fs > 0:
        soft_circle(c, CX, 410, 360, STINK, 0.3 + 0.3 * e * prog(t, 25.28, 0.3))
        c.save(); c.translate(CX, 410); c.scale(fs, fs); c.translate(-CX, -410)
        filter_block(c, CX, 410, 520, 150, "#E8F4F0")
        c.restore()
    # freezer panel with a fish
    ps = pop(t, 24.66, 0.4)
    if ps > 0:
        c.save(); c.translate(CX, 760); c.scale(ps, ps); c.translate(-CX, -760)
        rrect(c, CX - 300, 600, 600, 330, 36, P("#0E2A38"))
        rrect(c, CX - 300, 600, 600, 330, 36, P(ICE, 0.8, stroke=5))
        rrect(c, CX - 120, 572, 240, 56, 28, P(ICE))
        text(c, "FREEZER", CX, 600, 38, INK, "black")
        fish(c, CX - 20, 800, 1.1)
        c.restore()
    # stink lines rise, then get pulled into the filter
    pull = eio(prog(t, 25.28, 0.9))
    for k in range(5):
        x0 = CX - 160 + k * 80
        a = prog(t, 24.9, 0.3) * (1 - pull)
        if a > 0.01:
            stink_line(c, x0, 740, 0.8 + 0.2 * math.sin(t * 3 + k), t * 4 + k, 0.85 * a)
        if 0 < pull < 1:
            px = x0 + (CX - x0) * pull
            py = 640 - 230 * pull
            soft_circle(c, px, py, 40, STINK, 0.7 * (1 - pull))
    if t >= 25.9:
        for i in range(8):
            k = prog(t, 25.9 + i * 0.04, 0.6)
            if 0 < k < 1:
                ang = math.radians(i * 45)
                sparkle(c, CX + math.cos(ang) * 320 * eo(k), 410 + math.sin(ang) * 120 * eo(k), 16, WHITE, 1 - k)
    # 98.4% counter
    if t >= 26.46:
        v = count(t, 26.46, 1.6, 0, 98.4)
        sc = pop(t, 26.46, 0.4) * (1 + 0.07 * decay(t, 28.1, 7))
        text(c, f"{v:.1f}%", CX, 1030, 240, WHITE, "anton", stroke=16, shadow=1, scale=sc, glow=GREEN)
    s = pop(t, 28.6, 0.3)
    if s > 0:
        c.save()
        c.translate(CX, 1245)
        c.rotate(-5)
        c.scale(1 + 1.4 * (1 - eo(prog(t, 28.6, 0.15))), 1 + 1.4 * (1 - eo(prog(t, 28.6, 0.15))))
        a = clamp(prog(t, 28.6, 0.1) * 2)
        rrect(c, -260, -55, 520, 110, 18, P(RED, 0.2 * a))
        rrect(c, -260, -55, 520, 110, 18, P(RED, a, stroke=10))
        text(c, "BAU HANYIR", 0, 0, 76, RED, "anton", alpha=a)
        c.drawLine(-230, 0, -230 + 460 * eo(prog(t, 28.75, 0.2)), 0, P(WHITE, a, stroke=12))
        c.restore()


def shield_path(x, y, s):
    p = skia.Path()
    p.moveTo(x, y - 150 * s)
    p.cubicTo(x + 70 * s, y - 110 * s, x + 120 * s, y - 110 * s, x + 140 * s, y - 115 * s)
    p.cubicTo(x + 150 * s, y + 20 * s, x + 110 * s, y + 120 * s, x, y + 170 * s)
    p.cubicTo(x - 110 * s, y + 120 * s, x - 150 * s, y + 20 * s, x - 140 * s, y - 115 * s)
    p.cubicTo(x - 120 * s, y - 110 * s, x - 70 * s, y - 110 * s, x, y - 150 * s)
    p.close()
    return p


def germ(c, x, y, r, rot, a):
    if a <= 0.01:
        return
    for i in range(8):
        ang = math.radians(rot + i * 45)
        c.drawLine(x + math.cos(ang) * r, y + math.sin(ang) * r, x + math.cos(ang) * r * 1.45,
                   y + math.sin(ang) * r * 1.45, P(STINK, a, stroke=6))
        c.drawCircle(x + math.cos(ang) * r * 1.5, y + math.sin(ang) * r * 1.5, 6, P(STINK, a))
    c.drawCircle(x, y, r, P("#6FB82E", a))
    c.drawCircle(x - r * 0.3, y - r * 0.2, r * 0.18, P(INK, a))
    c.drawCircle(x + r * 0.3, y - r * 0.2, r * 0.18, P(INK, a))


def s_hygiene(c, t):  # 29.48 - 33.76  "Manakala dual hygiene system jaga kebersihan peti sejuk dan freezer"
    e = env(t)
    text(c, "DUAL HYGIENE", CX, 230, 140, YELLOW, "anton", stroke=14, shadow=1, scale=pop(t, 30.0, 0.4), glow=GOLD)
    text(c, "SYSTEM", CX, 360, 80, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 30.7, 0.35))
    # germs, burst when the shields switch on ("jaga")
    rng = np.random.default_rng(5)
    for i in range(12):
        gx, gy = rng.uniform(80, 1000), rng.uniform(480, 1220)
        if 300 < gx < 780 and 560 < gy < 1100:
            gx += 360 if gx > CX else -360
        k = prog(t, 31.18 + i * 0.03, 0.25)
        a = prog(t, 29.6 + i * 0.05, 0.3) * (1 - k)
        germ(c, gx + math.sin(t * 2 + i) * 14, gy + math.cos(t * 2.4 + i) * 14, rng.uniform(22, 34) * (1 + 0.5 * k), t * 30 + i * 20, a)
        if 0 < k < 1:
            c.drawCircle(gx, gy, 30 + 80 * eo(k), P(WHITE, 0.6 * (1 - k), stroke=6))
    for j, (x, t0, lbl, cc, tl) in enumerate(((330, 30.0, "PETI SEJUK", ICE, 32.18), (750, 30.38, "FREEZER", "#7FA7FF", 33.08))):
        s = pop(t, t0, 0.45)
        if s <= 0:
            continue
        y = 800
        on = prog(t, 31.18, 0.3)
        c.save(); c.translate(x, y); c.scale(s, s); c.translate(-x, -y)
        soft_circle(c, x, y, 330, cc, (0.2 + 0.4 * on) * (0.7 + 0.3 * e))
        sp = shield_path(x, y, 1.45)
        c.drawPath(sp, P("#000000", 0.45, blur=16))
        c.drawPath(sp, P(mix("#1C3440", cc, 0.35 + 0.65 * on)))
        c.drawPath(sp, P(WHITE, 0.9, stroke=10))
        c.drawPath(partial(check_path(x, y - 10, 120), eo(prog(t, 31.74 + j * 0.15, 0.3))), P(WHITE, stroke=26))
        c.restore()
        sticker(c, x, 1110, lbl, cc, INK, pop(t, tl, 0.35), size=54, rot=-3 if j == 0 else 3)


def heart_badge(c, x, y, s, t):
    if s <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    beat = 1 + 0.05 * abs(math.sin(t * 4))
    c.scale(beat, beat)
    c.drawPath(heart_path(0, 10, 190), P("#000000", 0.45, blur=16))
    c.drawPath(heart_path(0, 0, 190), P("#FF3D6E"))
    c.drawPath(heart_path(0, 0, 165), P(WHITE, 0.7, stroke=6))
    text(c, "COWAY", 0, -36, 62, WHITE, "black")
    text(c, "HEART", 0, 34, 70, WHITE, "anton")
    c.restore()


def cycle_arrows(c, x, y, r, rot, colr):
    for k in range(2):
        a0 = rot + k * 180
        arc = skia.Path().addArc(skia.Rect.MakeXYWH(x - r, y - r, 2 * r, 2 * r), a0, 140)
        c.drawPath(arc, P(colr, stroke=16))
        ae = math.radians(a0 + 140)
        hx_, hy = x + math.cos(ae) * r, y + math.sin(ae) * r
        tx, ty = -math.sin(ae), math.cos(ae)
        nx, ny = math.cos(ae), math.sin(ae)
        p = skia.Path().moveTo(hx_ + tx * 30, hy + ty * 30).lineTo(hx_ + nx * 24, hy + ny * 24) \
            .lineTo(hx_ - nx * 24, hy - ny * 24).close()
        c.drawPath(p, P(colr))


def s_service(c, t):  # 33.76 - 39.4  "Lagi senang, Coway Heart Service. Pasukan Cody datang tukar penapis secara berkala."
    e = env(t)
    move = eio(prog(t, 36.26, 0.5))
    text(c, "LAGI SENANG,", CX, 230, 90, WHITE, "anton", stroke=12, shadow=1,
         scale=pop(t, 33.76, 0.35), alpha=1 - move)
    hx_, hy = CX + (270 - CX) * move, 620 + (330 - 620) * move
    hs = pop(t, 35.06, 0.45) * (1 - 0.45 * move)
    if hs > 0:
        rays(c, hx_, hy, 16, 700 * (1 - 0.5 * move), t * 25, PINK, 0.3 * (0.7 + 0.3 * e))
    heart_badge(c, hx_, hy, hs, t)
    text(c, "SERVICE", hx_, hy + (250 - 115 * move), 110 * (1 - 0.45 * move), YELLOW, "anton", stroke=12, shadow=1,
         scale=pop(t, 35.64, 0.35), glow=GOLD)
    if t < 36.0:
        return
    # fridge + technician
    fa = eo(prog(t, 36.1, 0.4))
    draw_fridge(c, 790, 930, 560, alpha=fa, glow=ICE, glow_a=0.35, rim=0.6)
    wx = -120 + 560 * eo(prog(t, 36.26, 1.1))
    walking = t < 37.36
    person(c, wx, 1215, 1.0, body=TEAL, walk=t * 12 if walking else None)
    lab = pop(t, 36.82, 0.35)
    if lab > 0:
        c.save(); c.translate(wx, 725); c.scale(lab, lab)
        rrect(c, -150, -40, 300, 80, 40, P(WHITE))
        text(c, "COWAY CODY", 0, 0, 44, INK, "black")
        c.restore()
    # filter swap at "tukar penapis"
    k = eo(prog(t, 37.66, 0.6))
    nfx, nfy = wx + 70 + (700 - wx - 70) * k, 1040 - (1040 - 980) * k - math.sin(math.pi * k) * 120
    if t >= 37.66:
        ok = prog(t, 37.66, 0.7)
        ofx, ofy = 760 - 300 * ok, 980 - 500 * ok + 600 * ok * ok
        if ok < 1:
            c.save(); c.translate(ofx, ofy); c.rotate(-140 * ok)
            filter_block(c, 0, 0, 150, 90, "#8A8F7A", 1 - ok)
            c.restore()
    c.save(); c.translate(nfx, nfy); c.rotate(-10 * (1 - k))
    filter_block(c, 0, 0, 150, 90, "#E8F4F0")
    c.restore()
    if 0 < prog(t, 38.2, 0.6) < 1:
        kk = prog(t, 38.2, 0.6)
        c.drawCircle(700, 980, 60 + 120 * eo(kk), P(WHITE, 0.6 * (1 - kk), stroke=8))
    # calendar + cycle arrows ("secara berkala")
    cs = pop(t, 38.34, 0.4)
    if cs > 0:
        c.save(); c.translate(780, 340); c.scale(cs * 0.62, cs * 0.62)
        cycle_arrows(c, 0, 10, 250, t * 120, YELLOW)
        c.restore()
        calendar(c, 780, 345, 0.5 * cs, "")
        c.drawPath(partial(check_path(780, 375, 70), eo(prog(t, 38.68, 0.3))), P(GREEN, stroke=18))
        text(c, "BERKALA", 780, 545, 56, YELLOW, "anton", stroke=8, shadow=1, scale=pop(t, 38.68, 0.35))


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
    if num:
        text(c, str(num), 0, 45, 170, INK, "anton")
    c.restore()


def s_relax(c, t):  # 39.4 - 41.64  "Awak tak perlu risau soal penjagaan."
    e = env(t)
    rays(c, CX, 760, 18, 1100, t * 20, TEAL, 0.25 + 0.15 * e)
    text(c, "TAK PERLU", CX, 215, 90, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 39.74, 0.35))
    text(c, "RISAU!", CX, 360, 190, YELLOW, "anton", stroke=16, shadow=1, scale=pop(t, 40.18, 0.4), glow=GOLD)
    s = pop(t, 39.4, 0.45)
    if s > 0:
        c.save(); c.translate(CX, 790); c.scale(s, s); c.translate(-CX, -790)
        c.drawCircle(CX, 790, 270, P(WHITE))
        c.drawCircle(CX, 790, 270, P(TEAL, stroke=14))
        relaxed = eo(prog(t, 40.18, 0.3))
        face(c, CX, 805, 205, False, relaxed, 0.3 + 0.7 * relaxed, 0, t)
        c.restore()
    b = pop(t, 40.18, 0.4)
    if b > 0:
        c.save(); c.translate(CX + 220, 1000); c.scale(b, b)
        c.drawCircle(0, 6, 92, P("#000000", 0.4, blur=12))
        c.drawCircle(0, 0, 90, P(GREEN))
        c.drawPath(check_path(0, 0, 95), P(WHITE, stroke=22))
        c.restore()
    for i in range(5):
        k = ((t - 40.3) * 0.6 + i / 5) % 1.0
        if t >= 40.3:
            c.drawPath(heart_path(CX - 300 + i * 150, 1150 - k * 300, 34), P(PINK, 0.8 * math.sin(math.pi * k)))


def gift_box(c, x, y, s, lid_t, t):
    if s <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    w, h = 300, 220
    if lid_t > 0:
        soft_circle(c, 0, -h / 2, 330, YELLOW, 0.7 * eo(lid_t))
        rays(c, 0, -h / 2, 14, 520, t * 40, "#FFF1C2", 0.5 * eo(lid_t))
        q = eo(prog(lid_t, 0.2, 0.8))
        text(c, "?", 0, -h / 2 - 150 * q, 170, WHITE, "anton", stroke=12, shadow=1, scale=q,
             rot=math.sin(t * 6) * 10, glow=GOLD)
    rrect(c, -w / 2, -h / 2 + 12, w, h, 18, P("#000000", 0.4, blur=14))
    rrect(c, -w / 2, -h / 2, w, h, 18, P("#E8364F"))
    c.drawRect(skia.Rect.MakeXYWH(-24, -h / 2, 48, h), P(YELLOW))
    k = eo(lid_t)
    c.save()
    c.translate(-260 * k, -h / 2 - 22 - 420 * k + 560 * k * k)
    c.rotate(-50 * k)
    rrect(c, -w / 2 - 16, -34, w + 32, 68, 14, P("#FF4D63", 1 - k * 0.7))
    c.drawRect(skia.Rect.MakeXYWH(-24, -34, 48, 68), P(YELLOW, 1 - k * 0.7))
    for sg in (-1, 1):
        c.drawOval(skia.Rect.MakeXYWH(sg * 38 - 38, -84, 76, 52), P(YELLOW, 1 - k * 0.7, stroke=14))
    c.restore()
    c.restore()


def confetti(c, t, t0, n=80, seed=4, cx=CX, cy=900):
    if t < t0:
        return
    rng = np.random.default_rng(seed)
    dt = t - t0
    cols = [YELLOW, TEAL, PINK, WHITE, "#7FA7FF"]
    for i in range(n):
        vx, vy = rng.uniform(-900, 900), rng.uniform(-1900, -700)
        x = cx + vx * dt
        y = cy + vy * dt + 1500 * dt * dt
        if y > H + 50:
            continue
        c.save()
        c.translate(x, y)
        c.rotate(rng.uniform(0, 360) + dt * rng.uniform(200, 700))
        c.drawRect(skia.Rect.MakeXYWH(-12, -6, 24, 12), P(cols[i % 5], 1 - prog(t, t0 + 1.8, 0.5)))
        c.restore()


def button(c, x, y, w, h, label, bg, fg, s, tap_t, t):
    if s <= 0:
        return
    press = 1 - 0.07 * math.sin(math.pi * prog(t, tap_t, 0.25))
    pulse = 1 + 0.03 * math.sin(t * 6) * prog(t, tap_t + 0.4, 0.3)
    c.save()
    c.translate(x, y)
    c.scale(s * press * pulse, s * press * pulse)
    rrect(c, -w / 2, -h / 2 + 8, w, h, h / 2, P("#000000", 0.4, blur=14))
    rrect(c, -w / 2, -h / 2, w, h, h / 2, P(bg))
    ix = -w / 2 + h * 0.62
    rrect(c, ix - 34, -28, 68, 50, 16, P(fg))
    c.drawPath(skia.Path().moveTo(ix - 18, 18).lineTo(ix - 26, 36).lineTo(ix + 2, 20).close(), P(fg))
    for k in (-1, 0, 1):
        c.drawCircle(ix + k * 16, -3, 5, P(bg))
    text(c, label, 36, 0, 66, fg, "anton")
    c.restore()
    if t >= tap_t:
        k = prog(t, tap_t, 0.5)
        c.drawCircle(x + w * 0.25, y + 10, 30 + 140 * eo(k), P(WHITE, 0.5 * (1 - k), stroke=8))
        c.drawCircle(x + w * 0.25, y + 10, 26, P(WHITE, 0.6 * (1 - k)))


def s_cta(c, t):  # 41.64 - end  "Berminat? Mesej saya sekarang. Hadiah misteri menanti anda yang bertuah."
    e = env(t)
    rays(c, CX, 720, 20, 1300, t * 18, YELLOW, 0.22 + 0.15 * e)
    text(c, "BERMINAT?", CX, 250, 200, YELLOW, "anton", stroke=16, shadow=1,
         scale=pop(t, 41.64, 0.4) * (1 + 0.02 * math.sin(t * 4)), glow=GOLD)
    side = eio(prog(t, 43.66, 0.5))
    fx = CX + (300 - CX) * side
    draw_fridge(c, fx, 740, 640 * pop(t, 41.7, 0.45), glow=ICE, glow_a=0.45 + 0.25 * e,
                shine=(t - 42.0) % 3.0 / 1.0 if t > 42.0 else None)
    # gift
    gs = pop(t, 43.66, 0.45) * (1 + 0.03 * math.sin(t * 5))
    gift_box(c, 760, 840, gs, prog(t, 44.74, 0.5), t)
    if t >= 43.66:
        text(c, "HADIAH MISTERI", 760, 1035, 70, WHITE, "anton", stroke=10, shadow=1, scale=pop(t, 43.66, 0.35))
    button(c, CX, 1190, 780, 140, "MESEJ SAYA SEKARANG", YELLOW, INK, pop(t, 42.66, 0.4), 43.08, t)
    if t >= 45.42:
        rrect(c, CX - 380, 1310, 760, 100, 50, P("#000000", 0.45 * eo(prog(t, 45.42, 0.3))))
        text(c, "UNTUK YANG BERTUAH!", CX, 1360, 64, WHITE, "anton", scale=pop(t, 45.42, 0.35))
    confetti(c, t, 45.6, cx=770, cy=800)
    if t >= 46.4:
        for i in range(8):
            ang = i * 45 + t * 30
            sparkle(c, 770 + math.cos(math.radians(ang)) * 230, 800 + math.sin(math.radians(ang)) * 140,
                    12 + 4 * math.sin(t * 6 + i), WHITE, 0.7)


SCENES = [
    (0.0, 3.3, s_hook), (3.3, 7.4, s_reveal), (7.4, 11.7, s_capacity), (11.7, 18.26, s_zones),
    (18.26, 23.54, s_inverter), (23.54, 29.48, s_odour), (29.48, 33.76, s_hygiene), (33.76, 39.4, s_service),
    (39.4, 41.64, s_relax), (41.64, DUR + 1, s_cta),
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
