#!/usr/bin/env python3
"""Render the Coway inverter-aircon video (1080x1920, 30 fps), frame by frame, synced to the
voiceover's word timings and to the music grid in timeline.py.

    python3 aircon/render.py                      # full render -> output/_ac_video_only.mp4
    python3 aircon/render.py --still 35.6 a.png   # one frame, for checking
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
sys.path.insert(0, HERE)
import timeline as TL  # noqa: E402

W, H, FPS = 1080, 1920, 30
DUR = TL.DUR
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


YELLOW, WHITE, INK, GOLD = "#FFD23F", "#FFFFFF", "#071521", "#FFB547"
RED, HOT, ORANGE = "#FF3B3B", "#FF5A1F", "#FF8A00"
ICE, CYAN, GREEN = "#BFF3FF", "#2FD4FF", "#4CFF8A"
SKIN, PINK = "#F2C49B", "#FF6B8B"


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


def pop(t, t0, d=0.32):
    return eob(prog(t, t0, d)) if t >= t0 else 0.0


def slam(t, t0, d=0.16, big=2.4):
    """Scale for a word that crashes in from large to 1.0."""
    if t < t0:
        return 0.0
    return 1 + (big - 1) * (1 - eo(prog(t, t0, d)))


def decay(t, t0, k=8.0):
    return math.exp(-(t - t0) * k) if t >= t0 else 0.0


def win(t, t0, t1, fi=0.12, fo=0.12):
    """1 inside [t0, t1], with fades."""
    return eo(prog(t, t0, fi)) * (1 - eo(prog(t, t1, fo)))


# ------------------------------------------------------------------ assets
FONTS = os.path.join(REPO, "video", "fonts")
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


def _load(name, grey=False):
    a = np.asarray(Image.open(os.path.join(HERE, name)).convert("RGBA")).copy()
    if grey:
        g = (a[..., :3].astype(np.float32) @ np.array([0.3, 0.59, 0.11]))[..., None]
        a[..., :3] = np.clip(g * 0.5, 0, 255).astype(np.uint8)
    return skia.Image.fromarray(a, colorType=skia.kRGBA_8888_ColorType)


UNIT_W = _load("unit_white.png")
UNIT_B = _load("unit_black.png")

_rng = np.random.default_rng(11)
GRAIN = []
for _ in range(6):
    n = _rng.integers(0, 256, (H // 2, W // 2), dtype=np.uint8)
    GRAIN.append(skia.Image.fromarray(np.stack([n, n, n, np.full_like(n, 255)], -1),
                                      colorType=skia.kRGBA_8888_ColorType))


def load_env():
    """Voice loudness per video frame, 0..1."""
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "assets", "voiceover.mp3"),
         "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop = 16000 // FPS
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(a) else 0
                    for i in range(NFRAMES)])
    rms = rms / (np.percentile(rms[rms > 0], 95) + 1e-9)
    out, v = np.zeros(NFRAMES), 0.0
    for i, x in enumerate(np.clip(rms, 0, 1.2)):
        v = x if x > v else v * 0.82 + x * 0.18
        out[i] = v
    return np.clip(out, 0, 1)


ENV = load_env()


def env(t):
    return float(ENV[min(NFRAMES - 1, max(0, int(t * FPS)))])


# ------------------------------------------------------------------ captions
WORDS = json.load(open(os.path.join(HERE, "captions.json")))
CAPTION_END = 58.3  # the finale's big type carries the last two lines
CAP_Y = 1500


def build_chunks(words):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        if (nxt is None or w.get("br") or len(cur) >= 3 or w["w"][-1] in ".,?" or nxt["s"] - w["e"] > 0.3
                or len(txt) + len(nxt["w"]) > 17):
            chunks.append(cur)
            cur = []
    out = []
    for i, ch in enumerate(chunks):
        s, e = ch[0]["s"] - 0.06, ch[-1]["e"] + 0.4
        if i + 1 < len(chunks):
            e = max(min(e, chunks[i + 1][0]["s"] - 0.06), ch[-1]["e"])
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)


def clean(w):
    return w.strip(".,?").upper()


def draw_captions(c, t):
    if t >= CAPTION_END:
        return
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        size, gap = 72, 22
        f = font("black", size)
        widths = [f.measureText(clean(w["w"])) for w in ch]
        act = [w["s"] - 0.03 <= t < w["e"] + 0.02 for w in ch]
        scs = [1.0 + 0.16 * eob(prog(t, w["s"] - 0.03, 0.16)) if a else 1.0 for w, a in zip(ch, act)]
        total = sum(wd * sc for wd, sc in zip(widths, scs)) + gap * (len(ch) - 1)
        k = min(1.0, 960 / total)
        a_in, a_out = eo(prog(t, s, 0.1)), 1 - prog(t, e - 0.08, 0.08)
        y = CAP_Y + (1 - a_in) * 26
        bk = k * (0.88 + 0.12 * eob(prog(t, s, 0.22)))
        c.save()
        c.translate(CX, y)
        c.scale(bk, bk)
        c.translate(-CX, -y)
        x = CX - total / 2
        for w, wd, sc, active in zip(ch, widths, scs, act):
            spoken = t >= w["s"] - 0.03
            colr = YELLOW if active else (WHITE if spoken else "#C9D6DD")
            text(c, clean(w["w"]), x + wd * sc / 2, y, size, colr, "black", stroke=13, shadow=1,
                 alpha=a_in * a_out * (1 if spoken else 0.7), scale=sc)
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
        c.drawString(s, ox, base, f, P(glow, 0.85 * alpha, blur=size * 0.22))
    if shadow:
        c.drawString(s, ox, base + size * 0.08, f, P("#000000", 0.55 * shadow * alpha, blur=size * 0.1))
    if stroke:
        c.drawString(s, ox, base, f, P(stroke_col, alpha, stroke=stroke))
    c.drawString(s, ox, base, f, P(colr, alpha))
    c.restore()
    return w * scale


def fit(s, size, maxw, fnt="anton"):
    return min(size, size * maxw / max(1, font(fnt, size).measureText(s)))


def big(c, s, y, size, t, t0, colr=WHITE, fnt="anton", glow=None, mode="pop", maxw=980, stroke=None,
        alpha=1.0, rot=0.0, x=CX):
    """Headline word: fitted to width, popped or slammed in at t0."""
    if t < t0:
        return
    size = fit(s, size, maxw, fnt)
    sc = pop(t, t0) if mode == "pop" else slam(t, t0)
    a = alpha * (eo(prog(t, t0, 0.08)) if mode == "slam" else 1)
    text(c, s, x, y, size, colr, fnt, stroke=stroke if stroke is not None else size * 0.09, shadow=1,
         alpha=a, scale=sc, glow=glow, rot=rot)


def glitch(c, s, y, size, t, t0, colr, amt, fnt="anton", maxw=980):
    if t < t0:
        return
    size = fit(s, size, maxw, fnt)
    sc = pop(t, t0, 0.28)
    if amt > 0.02:
        j = math.sin(t * 91) * 22 * amt
        text(c, s, CX - 14 * amt + j, y, size, "#FF2E63", fnt, alpha=0.75, scale=sc)
        text(c, s, CX + 14 * amt - j, y + 4 * amt, size, "#2FE6FF", fnt, alpha=0.75, scale=sc)
    text(c, s, CX, y, size, colr, fnt, stroke=size * 0.08, shadow=1, scale=sc)


def wave_text(c, s, x, y, size, colr, t, amp=10, fnt="anton", stroke_col=INK, glow=None, scale=1.0, alpha=1.0):
    """Letters bob like heat shimmer."""
    if scale <= 0.002:
        return
    f = font(fnt, size)
    ws = [f.measureText(ch) for ch in s]
    total = sum(ws)
    c.save()
    c.translate(x, y)
    c.scale(scale, scale)
    xx = -total / 2
    for i, (ch, cw) in enumerate(zip(s, ws)):
        dy = math.sin(t * 9 + i * 0.9) * amp
        text(c, ch, xx + cw / 2, dy, size, colr, fnt, stroke=size * 0.09, stroke_col=stroke_col, shadow=1,
             glow=glow, alpha=alpha)
        xx += cw
    c.restore()


def rrect(c, x, y, w, h, r, paint):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r), paint)


def soft_circle(c, x, y, r, colr, a):
    if a <= 0.003 or r <= 0:
        return
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(
        skia.Point(x, y), r, [col(colr, a), col(colr, a * 0.35), col(colr, 0)], [0, 0.45, 1]))
    c.drawCircle(x, y, r, p)


def segment(path, f0, f1):
    pm = skia.PathMeasure(path, False)
    d = skia.Path()
    L = pm.getLength()
    f0, f1 = clamp(f0), clamp(f1)
    if f1 > f0:
        pm.getSegment(L * f0, L * f1, d, True)
    return d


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


def shockwave(c, x, y, t, t0, colr, rmax=900, d=0.55, w=22):
    if t0 <= t < t0 + d:
        f = prog(t, t0, d)
        c.drawCircle(x, y, 60 + eo(f) * rmax, P(colr, 0.85 * (1 - f), stroke=w * (1 - f) + 2))


def speed_lines(c, x, y, t, colr, a, n=36, seed=3):
    if a <= 0.01:
        return
    r = np.random.default_rng(seed)
    for i in range(n):
        ang = r.uniform(0, 2 * math.pi)
        ph = (t * r.uniform(1.5, 2.6) + r.uniform(0, 1)) % 1.0
        r0 = 1300 * (1 - ph) + 120
        ln = 160 + 260 * (1 - ph)
        x0, y0 = x + math.cos(ang) * r0, y + math.sin(ang) * r0
        x1, y1 = x + math.cos(ang) * (r0 - ln), y + math.sin(ang) * (r0 - ln)
        c.drawLine(x0, y0, x1, y1, P(colr, a * ph, stroke=3 + 4 * ph))


def star_path(x, y, r, inner=0.45):
    p = skia.Path()
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rr = r if i % 2 == 0 else r * inner
        px, py = x + math.cos(ang) * rr, y + math.sin(ang) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    return p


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


def snowflake(c, x, y, r, rot, colr, a, sw=None):
    if a <= 0.01 or r <= 1:
        return
    p = P(colr, a, stroke=sw or max(2.0, r * 0.13))
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    for i in range(6):
        c.save()
        c.rotate(i * 60)
        c.drawLine(0, 0, 0, -r, p)
        c.drawLine(0, -r * 0.55, -r * 0.26, -r * 0.8, p)
        c.drawLine(0, -r * 0.55, r * 0.26, -r * 0.8, p)
        c.restore()
    c.restore()


def check_path(x, y, s):
    return skia.Path().moveTo(x - 0.5 * s, y).lineTo(x - 0.12 * s, y + 0.38 * s).lineTo(x + 0.55 * s, y - 0.4 * s)


def big_x(c, x, y, s, f, colr=RED, w=46):
    if f <= 0:
        return
    for k, (a0, a1) in enumerate((((-1, -1), (1, 1)), ((1, -1), (-1, 1)))):
        ff = clamp(f * 2 - k)
        if ff <= 0:
            continue
        x0, y0 = x + a0[0] * s, y + a0[1] * s
        x1, y1 = x + a1[0] * s, y + a1[1] * s
        c.drawLine(x0, y0, x0 + (x1 - x0) * ff, y0 + (y1 - y0) * ff, P("#000000", 0.4, stroke=w + 14, blur=6))
        c.drawLine(x0, y0, x0 + (x1 - x0) * ff, y0 + (y1 - y0) * ff, P(colr, stroke=w))


def stamp(c, s, x, y, size, t, t0, colr=RED, rot=-8):
    if t < t0:
        return
    sc = slam(t, t0, 0.14, 2.2)
    w = tw(s, size) + size * 0.7
    h = size * 1.45
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(sc, sc)
    rrect(c, -w / 2, -h / 2, w, h, size * 0.18, P(WHITE, 0.92))
    rrect(c, -w / 2 + 10, -h / 2 + 10, w - 20, h - 20, size * 0.14, P(colr, stroke=10))
    text(c, s, 0, 0, size, colr, "anton")
    c.restore()


def tw(s, size, fnt="anton"):
    return font(fnt, size).measureText(s)


def confetti(c, t, t0, n=70, seed=4, x0=CX, y0=700):
    if t < t0 or t > t0 + 2.6:
        return
    r = np.random.default_rng(seed)
    cols = [YELLOW, CYAN, PINK, GREEN, WHITE, GOLD]
    dt = t - t0
    for i in range(n):
        ang = r.uniform(-math.pi, 0)
        sp = r.uniform(700, 1500)
        vx, vy = math.cos(ang) * sp * 0.8, math.sin(ang) * sp
        x = x0 + vx * dt
        y = y0 + vy * dt + 1300 * dt * dt
        a = 1 - prog(t, t0 + 1.6, 1.0)
        c.save()
        c.translate(x, y)
        c.rotate(dt * r.uniform(200, 700))
        c.drawRect(skia.Rect.MakeXYWH(-9, -5, 18, 10), P(cols[i % len(cols)], a))
        c.restore()


# ------------------------------------------------------------------ props
def draw_unit(c, img, x, y, w, alpha=1.0, rot=0.0, glow=None, glow_a=0.5):
    if alpha <= 0.004 or w <= 1:
        return
    h = w * img.height() / img.width()
    if glow:
        soft_circle(c, x, y, w * 0.72, glow, glow_a * alpha)
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    rrect(c, -w * 0.47, -h * 0.3, w * 0.94, h * 0.86, h * 0.12, P("#000000", 0.5 * alpha, blur=w * 0.03))
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(alpha)
    c.drawImageRect(img, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), SAMP, p)
    c.restore()


def cold_wind(c, x, y, w, t, a, length=560, n=7, colr=ICE, spread=170):
    """Cool air flowing down out of a wall unit."""
    if a <= 0.01:
        return
    for i in range(n):
        fx = (i + 0.5) / n
        pth = skia.Path()
        for k in range(25):
            u = k / 24
            xx = x - w / 2 + fx * w + (fx - 0.5) * u * spread + math.sin(u * 5 + t * 3 + i) * 26 * u
            yy = y + u * length
            pth.moveTo(xx, yy) if k == 0 else pth.lineTo(xx, yy)
        ph = (t * 0.8 + i * 0.37) % 1.0
        c.drawPath(segment(pth, ph - 0.35, ph), P(colr, a * (1 - ph * 0.6), stroke=9))


def hot_wind(c, x, y, t, a, n=6, length=520):
    """Wavy air blowing sideways (fan)."""
    if a <= 0.01:
        return
    for i in range(n):
        pth = skia.Path()
        yy0 = y - 170 + i * 68
        for k in range(25):
            u = k / 24
            pth.moveTo(x + u * length, yy0 + math.sin(u * 7 - t * 8 + i) * 22) if k == 0 else \
                pth.lineTo(x + u * length, yy0 + math.sin(u * 7 - t * 8 + i) * 22)
        ph = (t * 1.3 + i * 0.23) % 1.0
        c.drawPath(segment(pth, ph - 0.4, ph), P(mix(WHITE, HOT, clamp(a * 1.2)), 0.85 * min(1, a + 0.4), stroke=10))


def bill(c, x, y, s, amount, rot=0.0, alpha=1.0):
    if alpha <= 0.004 or s <= 0.002:
        return
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    if alpha < 0.999:
        c.saveLayerAlpha(None, int(alpha * 255))
    w, h = 520, 640
    paper = skia.Path()
    paper.moveTo(-w / 2, -h / 2)
    paper.lineTo(w / 2, -h / 2)
    paper.lineTo(w / 2, h / 2)
    n = 13
    for i in range(n):
        xa = w / 2 - (i + 0.5) * w / n
        xb = w / 2 - (i + 1) * w / n
        paper.lineTo(xa, h / 2 - 22)
        paper.lineTo(xb, h / 2)
    paper.close()
    c.save()
    c.translate(16, 26)
    c.drawPath(paper, P("#000000", 0.5, blur=22))
    c.restore()
    c.drawPath(paper, P("#FBFBF7"))
    c.save()
    c.clipPath(paper, doAntiAlias=True)
    c.drawRect(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, 120), P(RED))
    c.restore()
    text(c, "BIL ELEKTRIK", 0, -h / 2 + 60, 58, WHITE, "black")
    for i, ww in enumerate((380, 300, 420, 260)):
        rrect(c, -w / 2 + 50, -h / 2 + 160 + i * 48, ww, 18, 9, P("#D7DCE0"))
    c.drawLine(-w / 2 + 40, 70, w / 2 - 40, 70, P("#B9C0C6", stroke=4))
    text(c, "JUMLAH PERLU BAYAR", 0, 112, 34, "#7A848C", "bold")
    text(c, f"RM{amount:,.2f}", 0, 205, fit(f"RM{amount:,.2f}", 118, 440), RED, "anton")
    if alpha < 0.999:
        c.restore()
    c.restore()


def arrow_up(c, x, y, s, colr=RED, a=1.0):
    if s <= 0.01:
        return
    p = skia.Path()
    pts = [(0, -1), (0.62, -0.25), (0.24, -0.25), (0.24, 1), (-0.24, 1), (-0.24, -0.25), (-0.62, -0.25)]
    for i, (px, py) in enumerate(pts):
        p.moveTo(x + px * s, y + py * s) if i == 0 else p.lineTo(x + px * s, y + py * s)
    p.close()
    c.drawPath(p, P(colr, 0.6 * a, blur=s * 0.12))
    c.drawPath(p, P(colr, a))
    c.drawPath(p, P(WHITE, a, stroke=10))


def moon(c, x, y, r, a=1.0):
    soft_circle(c, x, y, r * 2.2, "#FFF2B0", 0.25 * a)
    m = skia.Path().addCircle(x, y, r)
    cut = skia.Path().addCircle(x + r * 0.45, y - r * 0.25, r * 0.85)
    res = skia.Op(m, cut, skia.PathOp.kDifference_PathOp)
    c.drawPath(res, P("#FFF2B0", a))


def night_stars(c, t, a, n=40, seed=9, ymax=900):
    r = np.random.default_rng(seed)
    for i in range(n):
        x, y, s, ph = r.uniform(30, W - 30), r.uniform(80, ymax), r.uniform(4, 11), r.uniform(0, 6.3)
        tw_ = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 3 + ph))
        sparkle(c, x, y, s, WHITE, a * tw_)


def face(c, cx, cy, r, closed=0.0, smile=0.0, tears=0.0, t=0.0, sad=0.0, female=False, tired=0.0):
    if female:
        rrect(c, cx - r * 1.12, cy - r * 0.95, r * 2.24, r * 2.05, r * 0.9, P("#1C1C1C"))
    c.drawCircle(cx, cy + r * 0.06, r * 1.04, P("#000000", 0.35, blur=r * 0.12))
    for sg in (-1, 1):
        c.drawCircle(cx + sg * r * 0.95, cy + r * 0.05, r * 0.17, P("#E4AE84"))
    c.drawCircle(cx, cy, r, P(SKIN))
    hp = skia.Path()
    hp.moveTo(cx - r * 1.0, cy - r * 0.05)
    hp.cubicTo(cx - r * 1.05, cy - r * 1.25, cx + r * 1.05, cy - r * 1.25, cx + r * 1.0, cy - r * 0.05)
    hp.cubicTo(cx + r * 0.85, cy - r * 0.55, cx + r * 0.2, cy - r * 0.62, cx - r * 0.3, cy - r * 0.5)
    hp.cubicTo(cx - r * 0.7, cy - r * 0.45, cx - r * 0.9, cy - r * 0.3, cx - r * 1.0, cy - r * 0.05)
    c.drawPath(hp, P("#1C1C1C"))
    ey = cy - r * 0.05
    brow = P("#1C1C1C", stroke=r * 0.06)
    for sg in (-1, 1):
        ex = cx + sg * r * 0.36
        lift = sad * r * 0.1 * -sg
        c.drawLine(ex - r * 0.16, ey - r * 0.3 + lift, ex + r * 0.16, ey - r * 0.3 - lift, brow)
        if tired > 0:
            bag = skia.Path().addArc(skia.Rect.MakeXYWH(ex - r * 0.15, ey - r * 0.06, r * 0.3, r * 0.22), 20, 140)
            c.drawPath(bag, P("#8A5A8C", 0.7 * tired, stroke=r * 0.04))
        if closed < 0.5:
            c.drawCircle(ex, ey, r * 0.085, P(WHITE))
            c.drawCircle(ex, ey, r * 0.06, P("#2A1A12"))
            c.drawCircle(ex + r * 0.02, ey - r * 0.02, r * 0.018, P(WHITE))
            if tired > 0:
                c.drawArc(skia.Rect.MakeXYWH(ex - r * 0.1, ey - r * 0.1, r * 0.2, r * 0.2), 180, 180, True, P(SKIN))
                c.drawLine(ex - r * 0.11, ey, ex + r * 0.11, ey, P("#2A1A12", stroke=r * 0.03))
        else:
            arc = skia.Path().addArc(skia.Rect.MakeXYWH(ex - r * 0.14, ey - r * 0.1, r * 0.28, r * 0.16), 15, 150)
            c.drawPath(arc, P("#2A1A12", stroke=r * 0.045))
    c.drawCircle(cx, cy + r * 0.15, r * 0.06, P("#E4AE84"))
    if smile > 0:
        for sg in (-1, 1):
            c.drawOval(skia.Rect.MakeXYWH(cx + sg * r * 0.55 - r * 0.14, cy + r * 0.22, r * 0.28, r * 0.14),
                       P(PINK, 0.5 * smile, blur=r * 0.04))
    my = cy + r * 0.48
    mw = r * (0.22 + 0.12 * smile)
    mth = skia.Path().moveTo(cx - mw, my - smile * r * 0.06)
    if sad > 0:
        wob = math.sin(t * 22) * r * 0.02 * sad
        mth = skia.Path().moveTo(cx - mw, my + r * 0.04)
        mth.quadTo(cx, my - r * 0.12 * sad + wob, cx + mw, my + r * 0.04)
    else:
        mth.quadTo(cx, my + smile * r * 0.3, cx + mw, my - smile * r * 0.06)
    c.drawPath(mth, P("#7A3B2E", stroke=r * 0.05))
    if tears > 0:
        for sg in (-1, 1):
            for k in range(3):
                ph = ((t * 1.1 + k / 3 + (0.15 if sg > 0 else 0)) % 1.0)
                tx, ty = cx + sg * (r * 0.4 + ph * r * 0.06), ey + r * 0.12 + ph * r * 0.8
                rr = r * 0.06
                dp = skia.Path()
                dp.moveTo(tx, ty - rr * 2.2)
                dp.quadTo(tx + rr * 1.1, ty - rr * 0.2, tx, ty + rr)
                dp.quadTo(tx - rr * 1.1, ty - rr * 0.2, tx, ty - rr * 2.2)
                c.drawPath(dp, P("#8FD3FF", tears * (1 - ph)))


def sweat(c, cx, cy, r, t, a):
    if a <= 0.01:
        return
    for k, (ox, oy) in enumerate(((-0.85, -0.45), (0.8, -0.55), (-0.55, -0.85), (0.95, 0.0))):
        ph = (t * 1.3 + k * 0.29) % 1.0
        tx, ty = cx + ox * r, cy + oy * r + ph * r * 0.7
        rr = r * 0.07
        dp = skia.Path()
        dp.moveTo(tx, ty - rr * 2.3)
        dp.quadTo(tx + rr * 1.2, ty - rr * 0.2, tx, ty + rr)
        dp.quadTo(tx - rr * 1.2, ty - rr * 0.2, tx, ty - rr * 2.3)
        c.drawPath(dp, P("#9EDCFF", a * (1 - ph * 0.7)))
        c.drawPath(dp, P(WHITE, a * 0.6 * (1 - ph), stroke=2))


def heat_lines(c, x, y, w, t, a, colr=HOT):
    if a <= 0.01:
        return
    for i in range(3):
        pth = skia.Path()
        x0 = x - w / 2 + i * w / 2
        for k in range(16):
            u = k / 15
            px = x0 + math.sin(u * 8 + t * 7 + i) * 14
            py = y - u * 150
            pth.moveTo(px, py) if k == 0 else pth.lineTo(px, py)
        ph = (t * 1.2 + i * 0.33) % 1
        c.drawPath(segment(pth, ph * 0.5, 0.5 + ph * 0.5), P(colr, a * 0.9, stroke=8))


def kid_bed(c, x, y, s, t, closed=0.0, sad=0.0, tears=0.0, swt=0.0, wriggle=0.0, wet=0.0, smile=0.0,
            blanket="#3F7FD6"):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rrect(c, -390, -290, 780, 140, 50, P("#6B4330"))
    rrect(c, -370, -230, 740, 560, 40, P("#000000", 0.4, blur=20))
    rrect(c, -370, -230, 740, 560, 40, P("#E6EDF5"))
    rrect(c, -220, -210, 440, 190, 70, P(WHITE))
    if wet > 0:
        c.drawOval(skia.Rect.MakeXYWH(-190, -190, 380, 160), P("#7FB8E8", 0.55 * wet, blur=18))
    c.save()
    c.translate(0, -110)
    c.rotate(wriggle)
    face(c, 0, 0, 100, closed=closed, smile=smile, tears=tears, t=t, sad=sad)
    sweat(c, 0, 0, 100, t, swt)
    c.restore()
    rrect(c, -380, -10, 760, 350, 40, P(blanket))
    for i in range(5):
        c.drawLine(-330 + i * 165, 20, -330 + i * 165 + 80, 300, P(WHITE, 0.12, stroke=26))
    rrect(c, -380, -10, 760, 46, 22, P(WHITE, 0.85))
    c.restore()


def zzz(c, x, y, t, a, size=60):
    for i in range(3):
        ph = (t * 0.6 + i / 3) % 1.0
        text(c, "Z", x + ph * 120 + math.sin(t * 2 + i) * 12, y - ph * 220, size * (0.6 + 0.6 * ph), ICE, "black",
             stroke=8, alpha=a * math.sin(ph * math.pi))


def fan(c, x, y, r, ang, lvl, t):
    rrect(c, x - 18, y + r * 0.9, 36, 520, 18, P("#C9D2DA"))
    c.drawOval(skia.Rect.MakeXYWH(x - 190, y + r * 0.9 + 480, 380, 90), P("#000000", 0.4, blur=10))
    rrect(c, x - 180, y + r * 0.9 + 470, 360, 84, 42, P("#DDE4EA"))
    for i in range(3):
        bx = x - 100 + i * 100
        on = lvl >= i + 1
        if on:
            c.drawCircle(bx, y + r * 0.9 + 512, 44, P(RED if i == 2 else ORANGE, 0.6, blur=16))
        c.drawCircle(bx, y + r * 0.9 + 512, 30, P((RED if i == 2 else ORANGE) if on else "#9AA6B0"))
        text(c, str(i + 1), bx, y + r * 0.9 + 512, 34, WHITE, "black")
    soft_circle(c, x, y, r * 1.2, HOT, 0.15 + 0.1 * lvl)
    c.drawCircle(x, y, r, P("#1A2A3A", 0.6))
    for k in range(3):
        c.save()
        c.translate(x, y)
        c.rotate(ang + k * 120)
        c.drawOval(skia.Rect.MakeXYWH(-r * 0.24, -r * 0.92, r * 0.48, r * 0.82), P("#9FD9FF", 0.9 if lvl < 3 else 0.55))
        c.restore()
    if lvl >= 2:
        c.drawCircle(x, y, r * 0.85, P("#9FD9FF", 0.12 * lvl, blur=20))
    for k in range(18):
        a = math.radians(k * 20)
        c.drawLine(x + math.cos(a) * r * 0.2, y + math.sin(a) * r * 0.2, x + math.cos(a) * r, y + math.sin(a) * r,
                   P(WHITE, 0.35, stroke=3))
    for rr in (r, r * 0.68, r * 0.36):
        c.drawCircle(x, y, rr, P(WHITE, 0.85, stroke=7))
    c.drawCircle(x, y, r * 0.15, P("#E8EEF3"))
    c.drawCircle(x, y, r * 0.06, P("#9AA6B0"))


def thermometer(c, x, y, h, lvl, temp):
    rrect(c, x - 46, y - h / 2, 92, h, 46, P(WHITE, 0.95))
    c.drawCircle(x, y + h / 2 + 34, 78, P(WHITE, 0.95))
    fill = (h - 60) * lvl
    rrect(c, x - 24, y + h / 2 - fill, 48, fill + 40, 24, P(RED))
    c.drawCircle(x, y + h / 2 + 34, 58, P(RED))
    soft_circle(c, x, y + h / 2 + 34, 160, RED, 0.35 * lvl)
    for i in range(8):
        yy = y - h / 2 + 50 + i * (h - 100) / 7
        c.drawLine(x + 50, yy, x + 76, yy, P(WHITE, 0.8, stroke=5))
    text(c, f"{temp:.0f}°C", x, y - h / 2 - 70, 90, RED if lvl > 0.7 else WHITE, "anton", stroke=9, shadow=1)


def alarm_clock(c, x, y, r, t, ring):
    rot = ring * math.sin(t * 55) * 9
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    for sg in (-1, 1):
        c.drawLine(sg * r * 0.55, r * 0.75, sg * r * 0.8, r * 1.1, P("#C0392B", stroke=r * 0.1))
        c.drawCircle(sg * r * 0.62, -r * 0.88, r * 0.34, P(GOLD))
    c.drawCircle(0, 0, r, P("#E23B3B"))
    c.drawCircle(0, 0, r * 0.82, P(WHITE))
    for k in range(12):
        a = math.radians(k * 30)
        c.drawLine(math.cos(a) * r * 0.66, math.sin(a) * r * 0.66, math.cos(a) * r * 0.74, math.sin(a) * r * 0.74,
                   P(INK, stroke=r * 0.04))
    c.drawLine(0, 0, 0, -r * 0.52, P(INK, stroke=r * 0.07))       # 6:00
    c.drawLine(0, 0, 0, r * 0.38, P(INK, stroke=r * 0.09))
    c.drawCircle(0, 0, r * 0.07, P(RED))
    c.restore()
    if ring > 0:
        for sg in (-1, 1):
            for k in range(3):
                rr = r * (1.15 + 0.22 * k)
                a0 = -40 if sg > 0 else 140
                arc = skia.Path().addArc(skia.Rect.MakeXYWH(x - rr, y - rr, rr * 2, rr * 2), a0 - 10, 60)
                c.drawPath(arc, P(YELLOW, ring * (0.5 + 0.5 * math.sin(t * 30 + k)), stroke=10))


def cloud(c, x, y, s, a, t):
    if a <= 0.01:
        return
    br = 1 + 0.02 * math.sin(t * 3)
    blobs = [(-260, 20, 150), (-120, -80, 170), (60, -100, 180), (230, -20, 160), (150, 110, 150),
             (-60, 120, 160), (-230, 140, 120)]
    p = skia.Path()
    for bx, by, br_ in blobs:
        p.addCircle(x + bx * s * br, y + by * s * br, br_ * s * br)
    p = skia.Op(p, skia.Path(), skia.PathOp.kUnion_PathOp)
    c.drawPath(p, P("#DDEFFF", 0.16 * a))
    c.drawPath(p, P(WHITE, 0.9 * a, stroke=8))
    for k, (bx, by, rr) in enumerate(((-300, 330, 46), (-360, 430, 30), (-400, 505, 18))):
        c.drawCircle(x + bx * s, y + by * s, rr * s, P("#DDEFFF", 0.16 * a))
        c.drawCircle(x + bx * s, y + by * s, rr * s, P(WHITE, 0.9 * a, stroke=6))


def icon_person(c, x, y, s, colr, alpha=1.0):
    c.drawCircle(x, y - 62 * s, 26 * s, P(colr, alpha))
    c.save()
    c.clipRect(skia.Rect.MakeXYWH(x - 50 * s, y - 32 * s, 100 * s, 56 * s))
    rrect(c, x - 44 * s, y - 30 * s, 88 * s, 80 * s, 40 * s, P(colr, alpha))
    c.restore()


def bubble(c, x, y, w, h, label, colr, a):
    if a <= 0.01:
        return
    tail = skia.Path().moveTo(x - 16, y + h / 2 - 4).lineTo(x, y + h / 2 + 26).lineTo(x + 16, y + h / 2 - 4).close()
    rrect(c, x - w / 2, y - h / 2, w, h, h / 2, P(WHITE, a))
    c.drawPath(tail, P(WHITE, a))
    text(c, label, x, y, h * 0.5, colr, "black", alpha=a)


def toggle(c, x, y, f, a=1.0):
    """f: 0 = OFF (left), 1 = ON (right)."""
    w, h = 440, 200
    bg = mix("#8A1F2B", "#1FAE5B", f)
    rrect(c, x - w / 2, y - h / 2, w, h, h / 2, P(bg, a))
    rrect(c, x - w / 2, y - h / 2, w, h, h / 2, P(WHITE, 0.9 * a, stroke=8))
    text(c, "ON", x - 100, y, 70, WHITE, "black", alpha=a * f)
    text(c, "OFF", x + 90, y, 64, WHITE, "black", alpha=a * (1 - f))
    kx = x - w / 2 + h / 2 + f * (w - h)
    c.drawCircle(kx, y + 6, h * 0.42, P("#000000", 0.35 * a, blur=8))
    c.drawCircle(kx, y, h * 0.42, P(WHITE, a))


def house(c, x, y, s, a, t):
    p = skia.Path()
    p.moveTo(x, y - 300 * s)
    p.lineTo(x + 300 * s, y - 40 * s)
    p.lineTo(x + 230 * s, y - 40 * s)
    p.lineTo(x + 230 * s, y + 260 * s)
    p.lineTo(x - 230 * s, y + 260 * s)
    p.lineTo(x - 230 * s, y - 40 * s)
    p.lineTo(x - 300 * s, y - 40 * s)
    p.close()
    soft_circle(c, x, y, 560 * s, CYAN, 0.5 * a)
    c.drawPath(p, P("#0B2C4F", 0.85 * a))
    c.drawPath(p, P(WHITE, a, stroke=18 * s))
    beat = 1 + 0.08 * math.sin(t * 9) ** 8
    hp = skia.Path()
    for i in range(121):
        u = i / 120 * 2 * math.pi
        hx_ = 16 * math.sin(u) ** 3
        hy = 13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)
        px, py = x + hx_ * 7.5 * s * beat, y + 80 * s - hy * 7.5 * s * beat
        hp.moveTo(px, py) if i == 0 else hp.lineTo(px, py)
    hp.close()
    c.drawPath(hp, P(PINK, a * 0.6, blur=20))
    c.drawPath(hp, P(PINK, a))


def sun(c, x, y, r, t, a, colr=ORANGE):
    rays(c, x, y, 16, r * 2.6, t * 30, colr, 0.55 * a)
    soft_circle(c, x, y, r * 2.0, colr, 0.6 * a)
    c.drawCircle(x, y, r, P(mix(YELLOW, colr, 0.4), a))


# ------------------------------------------------------------------ background
PALETTE = [  # time, top, bottom, glow, cold(0 hot .. 1 cold)
    (0.0, "#4A0B0B", "#140202", "#FF4A1F", 0.0),
    (1.66, "#131238", "#04040F", "#FF6A3D", 0.0),
    (3.66, "#3A0A2C", "#0E020A", "#FF2E63", 0.0),
    (5.15, "#0E1236", "#03030C", "#FF5A3C", 0.0),
    (11.1, "#2E0F0A", "#0D0402", "#FF7A3D", 0.0),
    (16.7, "#1A1632", "#06050E", "#FF6A3D", 0.0),
    (20.9, "#14223A", "#050A12", "#8FB8FF", 0.3),
    (23.5, "#4A0B0B", "#140202", "#FF4A1F", 0.0),
    (27.25, "#2B1240", "#0A0412", "#FF6A3D", 0.0),
    (31.6, "#4A0B0B", "#140202", "#FF2E1F", 0.0),
    (33.95, "#050507", "#000000", "#FFFFFF", 0.0),
    (35.32, "#0A5596", "#021A33", "#3FD0FF", 1.0),
    (44.2, "#0A3D78", "#021226", "#FFD23F", 1.0),
    (46.45, "#0A5596", "#021A33", "#3FD0FF", 1.0),
    (48.4, "#0A1446", "#020410", "#6FA8FF", 1.0),
    (52.1, "#2B63C9", "#F5A25D", "#FFE08A", 0.6),
    (53.6, "#0A5596", "#021A33", "#3FD0FF", 1.0),
    (55.65, "#4A140B", "#160402", "#FF5A1F", 0.0),
    (58.3, "#073A6E", "#010A16", "#3FD0FF", 1.0),
]


def palette(t):
    cur = [hx(x) for x in PALETTE[0][1:4]] + [PALETTE[0][4]]
    for k in PALETTE[1:]:
        if t >= k[0]:
            f = eio(prog(t, k[0], 0.25))
            cur = [mix(cur[i], k[1 + i], f) for i in range(3)] + [cur[3] + (k[4] - cur[3]) * f]
    return cur


PARTS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(5, 16), _rng.uniform(0.25, 0.7),
          _rng.uniform(60, 180), _rng.uniform(0, 6.28)) for _ in range(40)]


def draw_bg(c, t):
    top, bot, glow, cold = palette(t)
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    e = env(t)
    soft_circle(c, CX, 760, 780 + 160 * e + 90 * beat_pulse(t), glow, 0.22 + 0.3 * e)
    for x, y, r, a, sp, ph in PARTS:
        if cold < 0.999:  # embers drift up
            yy = (y - t * sp) % (H + 100) - 50
            xx = x + math.sin(t * 1.3 + ph) * 40
            c.drawCircle(xx, yy, r * 0.5, P(mix(ORANGE, YELLOW, (ph % 1)), a * (1 - cold) * (0.6 + 0.5 * e),
                                            blur=3))
        if cold > 0.001:  # snow drifts down
            yy = (y + t * sp * 0.7) % (H + 100) - 50
            xx = x + math.sin(t * 0.8 + ph) * 50
            snowflake(c, xx, yy, r * 1.4, t * 40 + ph * 50, WHITE, a * 0.7 * cold)


def beat_pulse(t):
    i = int(np.searchsorted(KICK_ARR, t, side="right")) - 1
    return decay(t, float(KICK_ARR[i]), 9) if i >= 0 else 0.0


KICK_ARR = np.array(TL.KICKS)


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
    for tf in TL.FLASHES:
        a = 0.6 * decay(t, tf, 13) if t >= tf else 0
        if a > 0.01:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, a))
    # letterbox squeeze during the build-up to the reveal
    lb = eio(prog(t, 33.95, 1.2)) * (1 - prog(t, 35.32, 0.01))
    if lb > 0:
        c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 230 * lb), P("#000000"))
        c.drawRect(skia.Rect.MakeXYWH(0, H - 230 * lb, W, 230 * lb), P("#000000"))


def camera(t):
    dx = dy = z = 0.0
    for ti, amp in TL.IMPACTS:
        if t >= ti:
            k = math.exp(-(t - ti) * 9)
            dx += 30 * amp * k * math.sin((t - ti) * 73)
            dy += 30 * amp * k * math.cos((t - ti) * 57)
            z += 0.06 * amp * math.exp(-(t - ti) * 6)
    z += 0.022 * beat_pulse(t) + 0.012 * env(t)
    if 33.95 <= t < 35.32:  # slow push-in before the drop
        z += 0.14 * eio(prog(t, 33.95, 1.37))
    return dx, dy, 1 + z


# ------------------------------------------------------------------ scenes
def s_bill(c, t):  # 0 - 1.66  "Bil elektrik naik,"
    rays(c, CX, 720, 16, 1300, t * 30, HOT, 0.25)
    amt = 98.40 + 220 * eo(prog(t, 0.1, 0.6)) + 170 * eo(prog(t, 0.74, 0.5))
    sc = 1 + 0.5 * (1 - eo(prog(t, 0, 0.22)))
    bill(c, CX - 40, 720, sc * (1 + 0.06 * decay(t, 0.74, 7)), amt, rot=-5 + 3 * math.sin(t * 2))
    if t >= 0.74:
        arrow_up(c, 860, 760 - eo(prog(t, 0.74, 0.4)) * 180, 170 * pop(t, 0.74, 0.3))
    big(c, "BIL ELEKTRIK", 215, 130, t, 0.0, WHITE)
    big(c, "NAIK!", 1235, 250, t, 0.74, RED, glow=HOT, mode="slam")


def s_tidur(c, t):  # 1.66 - 3.66  "tapi anak masih tak boleh tidur."
    moon(c, 860, 300, 90)
    night_stars(c, t, 0.7, n=22, ymax=500)
    kid_bed(c, CX, 760, 0.95, t, closed=0, swt=0.8, wriggle=math.sin(t * 5) * 5)
    heat_lines(c, CX, 540, 260, t, 0.7)
    big(c, "ANAK", 230, 110, t, 1.84, WHITE)
    big(c, "TAK BOLEH", 1120, 120, t, 2.58, WHITE)
    big(c, "TIDUR", 1300, 210, t, 2.94, RED, glow=HOT, mode="slam")


def s_apa(c, t):  # 3.66 - 5.15  "Apa yang tak kena?"
    wob = math.sin(t * 6) * 8
    text(c, "?", CX + 20, 760, 980, RED, "anton", alpha=0.22, rot=wob, scale=pop(t, 3.66, 0.4))
    g = max(decay(t, 3.66, 6), decay(t, 4.32, 6))
    if g > 0.05:
        r = np.random.default_rng(int(t * 30))
        for _ in range(6):
            y = r.uniform(300, 1300)
            c.drawRect(skia.Rect.MakeXYWH(r.uniform(-200, 400), y, r.uniform(300, 900), r.uniform(6, 30)),
                       P(r.choice(["#FF2E63", "#2FE6FF", WHITE]), 0.5 * g))
    glitch(c, "APA YANG", 640, 150, t, 3.66, WHITE, decay(t, 3.66, 5))
    glitch(c, "TAK KENA?", 860, 230, t, 4.16, YELLOW, max(decay(t, 4.16, 5), decay(t, 4.32, 5)))


def s_jam(c, t):  # 5.15 - 6.75  "Pukul 2 pagi,"
    moon(c, 860, 250, 70)
    rrect(c, 120, 520, 840, 400, 60, P("#000000", 0.5, blur=30))
    rrect(c, 120, 520, 840, 400, 60, P("#07070C"))
    rrect(c, 120, 520, 840, 400, 60, P(RED, 0.8, stroke=8))
    digits = "1:57" if t < 5.32 else "1:59" if t < 5.42 else "2:00"
    if t >= 5.5:
        digits = "2:00"
    sc = 1 + 0.25 * decay(t, 5.5, 9)
    text(c, digits, CX, 720, 290, "#FF3030", "anton", glow="#FF3030", scale=sc)
    big(c, "PUKUL", 390, 110, t, 5.2, WHITE)
    big(c, "PAGI", 1100, 210, t, 5.78, YELLOW, mode="slam")


def _fan_angle(t):
    a, x = 0.0, 6.75
    while x < t:
        sp = 400 if x < 7.12 else 800 if x < 7.58 else 1300 if x < 7.86 else 2000
        a += sp / FPS
        x += 1 / FPS
    return a


def s_kipas(c, t):  # 6.75 - 11.1  "kipas dah pusing nombor 3 tapi angin yang keluar tetap panas."
    lvl = 1 if t < 7.58 else 2 if t < 7.86 else 3
    heat = eo(prog(t, 8.34, 1.9))
    fx = 380 if t < 8.34 else 380 - 120 * eo(prog(t, 8.34, 0.4))
    hot_wind(c, fx + 230, 640, t, heat if t >= 8.34 else 0.0)
    fan(c, fx, 640, 250, _fan_angle(t), lvl, t)
    a1 = 1 - eo(prog(t, 8.34, 0.2))
    big(c, "KIPAS NOMBOR", 230, 110, t, 6.84, WHITE, alpha=a1)
    if t >= 7.86 and a1 > 0:
        text(c, "3", 840, 640, 420, RED, "anton", stroke=22, glow=HOT, scale=slam(t, 7.86), alpha=a1)
    if t >= 8.34:
        thermometer(c, 870, 700, 520, 0.35 + 0.65 * heat, 30 + 8 * heat)
        big(c, "ANGIN TETAP", 230, 120, t, 9.74, WHITE)
    if t >= 10.26:
        sc = slam(t, 10.26, 0.16, 2.6)
        wave_text(c, "PANAS!", CX, 1290, 260, RED, t, amp=12, glow=HOT, scale=sc)


def s_peluh(c, t):  # 11.1 - 14.25  "Si kecil menggeliat, bantal basah dengan peluh."
    wr = math.sin((t - 11.62) * 10) * 16 * win(t, 11.62, 12.6, 0.1, 0.3)
    kid_bed(c, CX, 790, 1.08, t, closed=0.3, sad=0.5, swt=1.0, wriggle=wr, wet=eo(prog(t, 12.88, 0.8)))
    heat_lines(c, CX, 560, 280, t, 0.8)
    a1 = 1 - eo(prog(t, 12.66, 0.15))
    big(c, "SI KECIL", 200, 90, t, 11.22, WHITE, alpha=a1)
    big(c, "MENGGELIAT", 320, 150, t, 11.62, YELLOW, alpha=a1)
    big(c, "BANTAL BASAH", 210, 130, t, 12.88, CYAN, mode="slam")
    big(c, "PELUH!", 1300, 200, t, 13.64, YELLOW, mode="slam")


def s_terjaga(c, t):  # 14.25 - 16.7  "Sekejap-sekejap terjaga, menangis."
    awake = t >= 14.94
    shake = math.sin(t * 40) * 8 * decay(t, 14.94, 4)
    r = 250
    if awake:
        for k in range(10):
            a = math.radians(k * 36 + 18)
            ff = eo(prog(t, 14.94, 0.25)) * (1 - prog(t, 15.5, 0.3))
            c.drawLine(CX + math.cos(a) * r * 1.25, 700 + math.sin(a) * r * 1.25,
                       CX + math.cos(a) * r * (1.25 + 0.4 * ff), 700 + math.sin(a) * r * (1.25 + 0.4 * ff),
                       P(YELLOW, ff, stroke=16))
    face(c, CX + shake, 700, r, closed=0 if awake else 1, sad=1.0 if t >= 15.78 else 0.3,
         tears=eo(prog(t, 15.78, 0.3)), t=t)
    sweat(c, CX + shake, 700, r, t, 0.7)
    big(c, "SEKEJAP-SEKEJAP", 230, 110, t, 14.32, WHITE)
    big(c, "TERJAGA!", 1130, 190, t, 14.94, YELLOW, mode="slam")
    big(c, "MENANGIS", 1315, 130, t, 15.78, CYAN)


def s_makayah(c, t):  # 16.7 - 20.9  "Mak ayah pun tak dapat lelap, padahal esok pagi kena bangun pergi kerja."
    ph2 = eio(prog(t, 18.5, 0.5))
    y, r = 640 - 170 * ph2, 190 - 50 * ph2
    for i, (x, fem) in enumerate(((330, False), (750, True))):
        s = pop(t, 16.82 + 0.1 * i, 0.35)
        if s <= 0:
            continue
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        face(c, 0, 0, r, tired=1.0, female=fem, t=t, sad=0.3)
        c.restore()
    big(c, "MAK AYAH", 220, 120, t, 16.82, WHITE, alpha=1 - ph2)
    big(c, "TAK DAPAT LELAP", 1010, 130, t, 17.82, YELLOW, alpha=1 - ph2)
    if t >= 18.5:
        ring = 1.0 if t >= 19.58 else 0.0
        alarm_clock(c, CX, 980, 190 * pop(t, 18.5, 0.35), t, ring)
        big(c, "ESOK KENA KERJA!", 1300, 130, t, 19.58, RED, mode="slam")


def s_fikir(c, t):  # 20.9 - 23.5  "Nak pasang aircon? Dah lama terfikir."
    s = pop(t, 21.0, 0.45)
    cloud(c, CX, 760, 1.25 * s, 1.0, t)
    draw_unit(c, UNIT_W, CX, 740 + math.sin(t * 2) * 10, 560 * s, glow=CYAN, glow_a=0.35)
    if t >= 21.38:
        text(c, "?", 860, 520 + math.sin(t * 4) * 10, 200, YELLOW, "anton", stroke=14, scale=pop(t, 21.38), rot=12)
    big(c, "NAK PASANG", 200, 110, t, 21.0, WHITE)
    big(c, "AIRCON?", 330, 170, t, 21.38, CYAN, glow=CYAN)
    big(c, "DAH LAMA TERFIKIR...", 1230, 100, t, 22.1, WHITE)


def s_batal(c, t):  # 23.5 - 27.25  "Tapi setiap kali teringat bil elektrik, terus batal niat."
    dead = eo(prog(t, 26.2, 0.3))
    c.save()
    c.translate(CX, 640)
    c.scale(0.8, 0.8)
    c.translate(-CX, -640)
    cloud(c, CX, 640, 1.2, 1 - 0.5 * dead, t)
    draw_unit(c, UNIT_W, CX, 620, 540, alpha=1 - 0.6 * dead)
    c.restore()
    if t >= 24.4:
        f = eo(prog(t, 24.4, 0.32))
        bill(c, 1300 - 540 * f, 1500 - 620 * f, 0.62 + 0.1 * decay(t, 24.72, 8), 487.90, rot=12 - 4 * f)
    big(c, "TERINGAT BIL...", 200, 120, t, 24.4, WHITE)
    if t >= 26.2:
        big_x(c, CX, 620, 300, eo(prog(t, 26.2, 0.2)))
        stamp(c, "BATAL NIAT", CX, 1290, 130, t, 26.2)


def s_pelanggan(c, t):  # 27.25 - 31.6  "Ramai pelanggan saya cerita benda yang sama. Bukan dia orang tak nak hidup selesa."
    cols = ["#FF8A5B", "#FFD23F", "#4CC9F0", "#FF6B8B", "#9B8CFF"]
    xs = [130, 335, 540, 745, 950]
    ph2 = eio(prog(t, 29.52, 0.4))
    yy = 820 - 160 * ph2
    for i, (x, cl) in enumerate(zip(xs, cols)):
        s = pop(t, 27.72 + 0.1 * i, 0.35)
        bob = math.sin(t * 6 + i) * 6
        if s > 0:
            c.save()
            c.translate(x, yy + bob)
            c.scale(s, s)
            icon_person(c, 0, 0, 1.9, cl)
            c.restore()
        bubble(c, x, yy - 230 + bob, 170, 84, ["BIL!", "MAHAL!", "BIL!", "RISAU!", "BIL!"][i], RED,
               eo(prog(t, 28.34 + 0.12 * i, 0.15)) * (1 - ph2))
    a1 = 1 - ph2
    big(c, "RAMAI PELANGGAN", 220, 120, t, 27.4, YELLOW, alpha=a1)
    big(c, "CERITA BENDA SAMA", 340, 80, t, 28.34, WHITE, alpha=a1)
    big(c, "BUKAN TAK NAK", 1020, 120, t, 29.52, WHITE)
    big(c, "HIDUP SELESA", 1170, 170, t, 30.68, CYAN, glow=CYAN)


def s_melambung(c, t):  # 31.6 - 33.95  "Dia orang cuma takut bil melambung."
    x0, x1, y0, y1 = 150, 900, 1080, 520
    c.drawLine(x0, y1 - 20, x0, y0, P(WHITE, 0.7, stroke=8))
    c.drawLine(x0, y0, x1 + 20, y0, P(WHITE, 0.7, stroke=8))
    f = 0.55 * eo(prog(t, 31.8, 1.0)) + 0.45 * eo(prog(t, 32.86, 0.35))
    pth = skia.Path()
    pts = []
    for k in range(41):
        u = k / 40
        pts.append((x0 + u * (x1 - x0), y0 - (y0 - y1) * (u ** 3.2) - 40 * u))
    for i, (px, py) in enumerate(pts):
        pth.moveTo(px, py) if i == 0 else pth.lineTo(px, py)
    seg = segment(pth, 0, f)
    c.drawPath(seg, P(RED, 0.6, stroke=34, blur=14))
    c.drawPath(seg, P(RED, stroke=18))
    tip = pts[min(40, int(f * 40))]
    bill(c, tip[0] - 40, tip[1] - 90, 0.3, 487.90 + 600 * f, rot=-8)
    if t >= 32.86:
        arrow_up(c, tip[0] + 80, tip[1] - 60, 100 * pop(t, 32.86))
    big(c, "TAKUT BIL", 230, 140, t, 32.28, WHITE)
    big(c, "MELAMBUNG!", 1250, 210, t, 32.86, RED, glow=HOT, mode="slam")


def s_sebab(c, t):  # 33.95 - 35.32  "Sebab tu saya nak perkenalkan..."
    speed_lines(c, CX, 760, t, WHITE, 0.25 + 0.6 * prog(t, 34.4, 0.9))
    soft_circle(c, CX, 760, 200 + 500 * prog(t, 34.4, 0.9), CYAN, 0.15 + 0.5 * prog(t, 34.4, 0.9))
    big(c, "SEBAB TU...", 700, 170, t, 33.98, WHITE)
    big(c, "SAYA NAK", 880, 100, t, 34.4, WHITE)
    big(c, "PERKENALKAN", 1010, 150, t, 34.74, YELLOW, mode="slam")


def burst(c, t, t0, n=46, seed=5, x0=CX, y0=720):
    dt = t - t0
    if dt < 0 or dt > 2.2:
        return
    r = np.random.default_rng(seed)
    for i in range(n):
        ang = r.uniform(0, 2 * math.pi)
        sp = r.uniform(600, 1500)
        d = sp * (1 - math.exp(-dt * 3)) / 3
        snowflake(c, x0 + math.cos(ang) * d, y0 + math.sin(ang) * d, r.uniform(14, 34), dt * 120 + i * 20,
                  WHITE, 1 - prog(t, t0 + 1.0, 1.0))


def s_reveal(c, t):  # 35.32 - 36.6  "aircon Coway."
    rays(c, CX, 720, 20, 1400, t * 40, CYAN, 0.45)
    shockwave(c, CX, 720, t, 35.32, ICE, 1000, 0.6, 30)
    shockwave(c, CX, 720, t, 35.8, WHITE, 900, 0.5, 20)
    burst(c, t, 35.32)
    cold_wind(c, CX, 800, 820, t, 0.6 * eo(prog(t, 35.5, 0.4)))
    sc = pop(t, 35.32, 0.4) * (1 + 0.05 * decay(t, 35.8, 8))
    draw_unit(c, UNIT_W, CX, 720, 980 * sc, glow=CYAN, glow_a=0.7)
    big(c, "AIRCON", 330, 170, t, 35.32, WHITE, mode="slam")
    big(c, "COWAY", 1160, 260, t, 35.8, CYAN, glow=CYAN, mode="slam")


def s_inverter(c, t):  # 36.6 - 38.85  "Inverter. Sejuknya stabil."
    f = eo(prog(t, 36.6, 0.35))
    draw_unit(c, UNIT_B, CX + (1 - f) * 900, 600, 960, glow=CYAN, glow_a=0.75)
    cold_wind(c, CX, 690, 820, t, 0.45, length=240)
    big(c, "INVERTER", 300, 210, t, 36.66, WHITE, glow=CYAN, mode="slam")
    if t >= 37.5:
        a = eo(prog(t, 37.5, 0.2))
        rrect(c, 110, 880, 860, 300, 40, P("#021A33", 0.75 * a))
        rrect(c, 110, 880, 860, 300, 40, P(CYAN, 0.6 * a, stroke=5))
        pth = skia.Path()
        for k in range(61):
            u = k / 60
            px = 160 + u * 560
            py = 1030 + math.sin(u * 40) * 4 * (1 - u)
            pth.moveTo(px, py) if k == 0 else pth.lineTo(px, py)
        seg = segment(pth, 0, eo(prog(t, 37.5, 0.9)))
        c.drawPath(seg, P(CYAN, 0.6 * a, stroke=22, blur=10))
        c.drawPath(seg, P(ICE, a, stroke=12))
        text(c, "24°C", 840, 1030, 100, WHITE, "anton", alpha=a, glow=CYAN)
    big(c, "SEJUKNYA STABIL", 1300, 140, t, 38.08, CYAN, glow=CYAN)


def s_onoff(c, t):  # 38.85 - 40.5  "Kompresor tak asyik on off."
    st = 0.0
    for i, tt_ in enumerate(TL.TOGGLES):
        if t >= tt_:
            st = (i + 1) % 2
    prev = 1 - st
    last = max([x for x in TL.TOGGLES if x <= t], default=0)
    f = prev + (st - prev) * eo(prog(t, last, 0.08)) if last else 0.0
    toggle(c, CX, 640, f)
    # jagged on/off temperature line
    pth = skia.Path()
    for k in range(17):
        px = 140 + k * 50
        py = 900 + (-60 if k % 4 < 2 else 60)
        pth.moveTo(px, py) if k == 0 else pth.lineTo(px, py)
    c.drawPath(segment(pth, 0, eo(prog(t, 39.38, 0.8))), P(RED, stroke=12))
    if t >= 40.2:
        big_x(c, CX, 760, 300, eo(prog(t, 40.2, 0.2)), CYAN)
    big(c, "KOMPRESOR", 260, 150, t, 38.94, WHITE)
    big(c, "TAK ASYIK", 1130, 120, t, 39.38, WHITE)
    if t >= 39.8:
        x0 = CX - 150
        text(c, "ON", x0, 1280, 160, GREEN, "anton", stroke=14, scale=pop(t, 39.8))
        text(c, "OFF", x0 + 290, 1280, 160, RED, "anton", stroke=14, scale=pop(t, 40.1))


def s_bintang(c, t):  # 40.5 - 44.2  "Penarafan 5 bintang Suruhanjaya Tenaga, jimat tenaga."
    for i, ts in enumerate(TL.STARS):
        x = 180 + i * 180
        s = pop(t, ts, 0.35)
        if s > 0:
            c.drawPath(star_path(x, 560, 82 * s), P(GOLD, 0.6, blur=18))
            c.drawPath(star_path(x, 560, 82 * s), P(YELLOW))
            c.drawPath(star_path(x, 560, 82 * s), P(WHITE, stroke=6))
            for k in range(3):
                sparkle(c, x + math.cos(k * 2.1 + t) * 110, 560 + math.sin(k * 2.1 + t) * 110, 16, WHITE,
                        decay(t, ts, 3))
    big(c, "PENARAFAN", 260, 130, t, 40.6, WHITE)
    big(c, "5 BINTANG", 800, 190, t, 41.14, YELLOW, glow=GOLD, mode="slam")
    big(c, "SURUHANJAYA TENAGA", 940, 70, t, 41.84, WHITE, fnt="black")
    if t >= 43.2:
        bolt = skia.Path()
        for i, (px, py) in enumerate([(20, -90), (-50, 10), (0, 10), (-20, 90), (55, -15), (5, -15)]):
            bolt.moveTo(170 + px, 1210 + py) if i == 0 else bolt.lineTo(170 + px, 1210 + py)
        bolt.close()
        c.save()
        c.translate(170, 1210)
        c.scale(pop(t, 43.2), pop(t, 43.2))
        c.translate(-170, -1210)
        c.drawPath(bolt, P(GREEN, 0.6, blur=16))
        c.drawPath(bolt, P(GREEN))
        c.restore()
        big(c, "JIMAT TENAGA", 1210, 150, t, 43.2, GREEN, mode="slam", maxw=700, x=CX + 70)


def s_harga(c, t):  # 44.2 - 46.45  "Pakej sewa 100 ringgit per bulan."
    rays(c, CX, 760, 18, 1300, t * 35, YELLOW, 0.4 * eo(prog(t, 44.86, 0.3)))
    big(c, "PAKEJ SEWA", 300, 150, t, 44.3, WHITE)
    s = pop(t, 44.3, 0.4) * (1 + 0.06 * decay(t, 44.86, 8))
    if s > 0:
        c.save()
        c.translate(CX, 760)
        c.scale(s, s)
        c.rotate(-3)
        rrect(c, -400, -230, 800, 470, 60, P("#000000", 0.5, blur=30))
        p = skia.Paint(AntiAlias=True)
        p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, -230), skia.Point(0, 240)],
                                                   [col("#FFE27A"), col("#FFB020")]))
        rrect(c, -400, -230, 800, 470, 60, p)
        rrect(c, -385, -215, 770, 440, 50, P(WHITE, 0.7, stroke=6))
        if t >= 44.86:
            text(c, "RM100", 0, -30, 300, INK, "anton", scale=slam(t, 44.86, 0.14, 2.0))
        if t >= 45.9:
            text(c, "/ BULAN", 0, 160, 100, "#8A3A00", "anton", scale=pop(t, 45.9))
        c.restore()
    confetti(c, t, 44.86, x0=CX, y0=760)


def s_servis(c, t):  # 46.45 - 48.4  "Servis dan waranti ikut pakej."
    draw_unit(c, UNIT_W, CX, 400, 780, glow=CYAN, glow_a=0.5)
    for i, (lbl, ts) in enumerate((("SERVIS", 46.56), ("WARANTI", 46.98))):
        if t < ts:
            continue
        f = eo(prog(t, ts, 0.3))
        y = 760 + i * 200
        x = CX + (1 - f) * (-1200 if i == 0 else 1200)
        rrect(c, x - 380, y - 80, 760, 160, 80, P("#021A33", 0.8))
        rrect(c, x - 380, y - 80, 760, 160, 80, P(CYAN, stroke=6))
        c.drawCircle(x - 290, y, 56, P(GREEN))
        c.drawPath(segment(check_path(x - 290, y, 62), 0, eo(prog(t, ts + 0.15, 0.25))), P(WHITE, stroke=16))
        text(c, lbl, x + 50, y, 100, WHITE, "anton")
    big(c, "IKUT PAKEJ", 1230, 160, t, 47.4, YELLOW, glow=GOLD, mode="slam")


def s_malam(c, t):  # 48.4 - 52.1  "Bayangkan malam ni. Anak tidur lena sampai subuh."
    moon(c, 900, 230, 60, 0.9)
    night_stars(c, t, 0.8, n=30, seed=12, ymax=700)
    draw_unit(c, UNIT_W, CX, 330, 760, glow=CYAN, glow_a=0.4)
    cold_wind(c, CX, 420, 700, t, 0.5, length=380)
    kid_bed(c, CX, 930, 0.9, t, closed=1, smile=0.8, blanket="#5B6FD6")
    zzz(c, CX + 120, 760, t, eo(prog(t, 49.98, 0.4)))
    a1 = 1 - eo(prog(t, 49.98, 0.15))
    big(c, "BAYANGKAN MALAM NI...", 1290, 110, t, 48.6, WHITE, alpha=a1)
    big(c, "LENA SAMPAI SUBUH", 1290, 130, t, 50.56, ICE, glow=CYAN)


def s_segar(c, t):  # 52.1 - 53.6  "Mak ayah bangun segar."
    sun(c, CX, 860 - 160 * eo(prog(t, 52.1, 0.8)), 170, t, 1.0, colr=YELLOW)
    for i, (x, fem) in enumerate(((330, False), (750, True))):
        s = pop(t, 52.24 + 0.1 * i, 0.35)
        if s > 0:
            c.save()
            c.translate(x, 860)
            c.scale(s, s)
            face(c, 0, 0, 170, smile=1.0, female=fem, t=t)
            c.restore()
    big(c, "MAK AYAH", 280, 140, t, 52.24, WHITE)
    big(c, "BANGUN SEGAR!", 1220, 150, t, 52.9, YELLOW, mode="slam")


def s_rumah(c, t):  # 53.6 - 55.65  "Rumah jadi tempat paling selesa."
    s = pop(t, 53.7, 0.4)
    house(c, CX, 760, 1.05 * s, 1.0, t)
    for k in range(5):
        ang = t * 0.8 + k * 1.256
        snowflake(c, CX + math.cos(ang) * 420, 760 + math.sin(ang) * 380, 30, t * 60, ICE, 0.8 * s)
    big(c, "RUMAH", 240, 150, t, 53.7, WHITE)
    big(c, "PALING SELESA", 1220, 160, t, 54.56, CYAN, glow=CYAN, mode="slam")


def s_lari(c, t):  # 55.65 - 58.3  "Bukan tempat yang semua orang nak lari sebab panas."
    sun(c, CX, 680, 190 * (1 + 0.04 * math.sin(t * 8)), t, 1.0, colr=HOT)
    heat_lines(c, CX, 940, 500, t, 0.8)
    if t >= 57.8:
        big_x(c, CX, 680, 280, eo(prog(t, 57.8, 0.2)), CYAN)
    big(c, "BUKAN TEMPAT", 230, 130, t, 55.74, WHITE)
    big(c, "NAK LARI", 1100, 140, t, 57.18, WHITE)
    big(c, "SEBAB PANAS", 1250, 160, t, 57.5, RED, glow=HOT, mode="slam")


def s_final(c, t):  # 58.3 - end  "Tidur yang cukup bukan kemewahan. Itu keperluan."
    rays(c, CX, 600, 20, 1400, t * 20, CYAN, 0.25 + 0.3 * decay(t, 61.04, 2))
    shockwave(c, CX, 1150, t, 61.04, WHITE, 1100, 0.6, 30)
    f1, f2 = eo(prog(t, 58.3, 0.4)), eo(prog(t, 58.5, 0.4))
    draw_unit(c, UNIT_W, CX - (1 - f1) * 1100, 430, 860, glow=CYAN, glow_a=0.5)
    draw_unit(c, UNIT_B, CX + (1 - f2) * 1100, 770, 720, glow=CYAN, glow_a=0.4)
    out = eo(prog(t, 60.88, 0.2))
    big(c, "TIDUR YANG CUKUP", 1000, 130, t, 58.34, WHITE, alpha=1 - out)
    big(c, "BUKAN KEMEWAHAN", 1140, 130, t, 59.4, YELLOW, alpha=1 - out)
    big(c, "ITU", 965, 120, t, 60.88, WHITE)
    big(c, "KEPERLUAN.", 1160, 220, t, 61.04, CYAN, glow=CYAN, mode="slam")
    confetti(c, t, 61.04, n=60, seed=8, y0=1150)
    if t >= 61.9:
        s = pop(t, 61.9, 0.4)
        c.save()
        c.translate(CX, 1420)
        c.scale(s, s)
        rrect(c, -380, -70, 760, 140, 70, P("#000000", 0.4, blur=16))
        rrect(c, -380, -70, 760, 140, 70, P(YELLOW))
        text(c, "PAKEJ SEWA RM100 / BULAN", 0, 0, 62, INK, "anton")
        c.restore()


SCENE_FN = {n: globals()["s_" + n] for _, _, n in TL.SCENES}
SCENES = [(a, b, SCENE_FN[n]) for a, b, n in TL.SCENES]
XF = 0.14  # quick cross-fade + zoom punch between scenes
HARD_CUTS = {35.32}


def draw_frame(c, frame):
    t = frame / FPS
    draw_bg(c, t)
    dx, dy, z = camera(t)
    c.save()
    c.translate(CX + dx, H * 0.42 + dy)
    c.scale(z, z)
    c.translate(-CX, -H * 0.42)
    for i, (t0, t1, fn) in enumerate(SCENES):
        nxt_hard = i + 1 < len(SCENES) and SCENES[i + 1][0] in HARD_CUTS
        xf_out = 0.0 if nxt_hard else XF
        if not (t0 <= t < t1 + xf_out):
            continue
        hard_in = t0 in HARD_CUTS or t0 == 0
        a_in = 1.0 if hard_in else eo(prog(t, t0, XF))
        a_out = 1 - eo(prog(t, t1, XF)) if xf_out else 1.0
        a = a_in * a_out
        if a <= 0.004:
            continue
        sc = 1 + 0.12 * (1 - a_in) - 0.06 * (1 - a_out)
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
    tmp = os.path.join(out_dir, "_ac_parts")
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
    dst = os.path.join(out_dir, "_ac_video_only.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    dst], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", dst)


if __name__ == "__main__":
    main()
