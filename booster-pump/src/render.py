#!/usr/bin/env python3
"""Motion-graphics renderer for the booster-pump promo (1080x1920, 30 fps).

    python3 src/render.py                 -> build/video_only.mp4
    python3 src/render.py --still 5.2 x.png
Needs build/*.png from prep.py and build/clip*/ frames (see build.sh).
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
import skia

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import (BEAT, BOX_T, CLIP_T, CLIPS, DUR, FEATURE_T, FPS, H, HITS, MODEL_T,  # noqa: E402
                      SCENES, W, b)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, "build")
FONTS = os.path.join(os.path.dirname(ROOT), "video", "fonts")
CX = W / 2
NFRAMES = int(round(DUR * FPS))


# ------------------------------------------------------------------ helpers
def hx(h, a=1.0):
    h = h.lstrip("#")
    return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(255 * max(0, min(1, a))))


def clamp(x, a=0.0, c=1.0):
    return max(a, min(c, x))


def prog(t, t0, d):
    return clamp((t - t0) / d)


def eo(x):
    return 1 - (1 - x) ** 3


def eio(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eob(x, s=2.2):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def pop(t, t0, d=0.35):
    return eob(prog(t, t0, d))


NAVY, DEEP, BLUE, CYAN = "#041A33", "#06315C", "#0A6FD6", "#22C3FF"
YELLOW, GOLD, RED, WHITE, INK = "#FFD60A", "#F2B33D", "#FF3B3B", "#FFFFFF", "#0B0F1A"

TF = {k: skia.Typeface.MakeFromFile(os.path.join(FONTS, v)) for k, v in {
    "anton": "Anton-Regular.ttf", "black": "Poppins-Black.ttf",
    "xbold": "Poppins-ExtraBold.ttf", "bold": "Poppins-Bold.ttf"}.items()}
_FC = {}


def font(name, size):
    k = (name, int(size))
    if k not in _FC:
        f = skia.Font(TF[name], int(size))
        f.setEdging(skia.Font.Edging.kAntiAlias)
        _FC[k] = f
    return _FC[k]


def tw(s, size, fnt="anton"):
    return font(fnt, size).measureText(s)


def paint(colr, stroke=0, blur=0):
    p = skia.Paint(AntiAlias=True, Color=colr)
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        p.setStrokeJoin(skia.Paint.kRound_Join)
        p.setStrokeCap(skia.Paint.kRound_Cap)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def text(c, s, x, y, size, colr=WHITE, fnt="anton", align="c", stroke=0, stroke_col=INK, alpha=1.0,
         shadow=True):
    """Draw s with its baseline at y. align c/l/r."""
    f = font(fnt, size)
    w = f.measureText(s)
    x0 = x - w / 2 if align == "c" else (x - w if align == "r" else x)
    if shadow:
        c.drawString(s, x0, y + size * 0.06, f, paint(hx(INK, 0.45 * alpha), blur=size * 0.06))
    if stroke:
        c.drawString(s, x0, y, f, paint(hx(stroke_col, alpha), stroke=stroke))
    c.drawString(s, x0, y, f, paint(hx(colr, alpha)))
    return w


def fit_size(s, size, maxw, fnt="anton"):
    w = tw(s, size, fnt)
    return size if w <= maxw else size * maxw / w


def rrect(c, x, y, w, h, r, p):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r), p)


def load_img(name):
    return skia.Image.MakeFromEncoded(skia.Data.MakeFromFileName(os.path.join(BUILD, name)))


SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
IMG = {k: load_img(k + ".png") for k in
       ("pump380", "pump280", "pump210", "head", "flowswitch", "joint", "gasket")}


def draw_img(c, img, cx, cy, w=None, h=None, alpha=1.0, rot=0.0, shadow=True):
    """Draw image centred on (cx, cy) fitted to width w or height h."""
    s = (w / img.width()) if w else (h / img.height())
    iw, ih = img.width() * s, img.height() * s
    c.save()
    c.translate(cx, cy)
    c.rotate(rot)
    if shadow:
        sp = paint(hx("#000000", 0.35 * alpha), blur=26)
        c.drawOval(skia.Rect.MakeXYWH(-iw * 0.42, ih * 0.40, iw * 0.84, ih * 0.14), sp)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(alpha)
    c.drawImageRect(img, skia.Rect.MakeXYWH(-iw / 2, -ih / 2, iw, ih), SAMP, p)
    c.restore()
    return iw, ih


def drop_path(x, y, r):
    """water drop with the round bottom centred at (x, y)"""
    p = skia.Path()
    p.moveTo(x, y - r * 2.3)
    p.cubicTo(x + r * 0.35, y - r * 1.4, x + r, y - r * 0.8, x + r, y)
    p.arcTo(skia.Rect.MakeXYWH(x - r, y - r, 2 * r, 2 * r), 0, 180, False)
    p.cubicTo(x - r, y - r * 0.8, x - r * 0.35, y - r * 1.4, x, y - r * 2.3)
    p.close()
    return p


def check_mark(c, x, y, s, colr, width=None, f=1.0):
    p = skia.Path()
    p.moveTo(x - s * 0.5, y)
    p.lineTo(x - s * 0.12, y + s * 0.38)
    p.lineTo(x + s * 0.55, y - s * 0.4)
    if f < 1:
        m = skia.PathMeasure(p, False)
        seg = skia.Path()
        m.getSegment(0, m.getLength() * f, seg, True)
        p = seg
    c.drawPath(p, paint(hx(colr), stroke=width or s * 0.2))


def rays(c, x, y, n, r, rot, colr, a):
    p = skia.Path()
    for i in range(n):
        a0 = math.radians(rot + i * 360 / n)
        a1 = a0 + math.radians(360 / n * 0.45)
        p.moveTo(x, y)
        p.lineTo(x + r * math.cos(a0), y + r * math.sin(a0))
        p.lineTo(x + r * math.cos(a1), y + r * math.sin(a1))
        p.close()
    pt = paint(hx(colr, a))
    pt.setShader(skia.GradientShader.MakeRadial((x, y), r, [hx(colr, a), hx(colr, 0)]))
    c.drawPath(p, pt)


def glow(c, x, y, r, colr, a):
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial((x, y), r, [hx(colr, a), hx(colr, 0)]))
    c.drawCircle(x, y, r, p)


def pill(c, x, y, label, size, bg, fg, fnt="xbold", padx=34, alpha=1.0, align="c"):
    w = tw(label, size, fnt) + 2 * padx
    h = size * 1.75
    x0 = x - w / 2 if align == "c" else x
    rrect(c, x0, y - h / 2, w, h, h / 2, paint(hx(bg, alpha)))
    text(c, label, x0 + w / 2, y + size * 0.36, size, fg, fnt, alpha=alpha, shadow=False)
    return w


# ------------------------------------------------------------------ background
_rng = np.random.default_rng(7)
BUBBLES = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(5, 26), _rng.uniform(40, 150),
            _rng.uniform(0, 6.28), _rng.uniform(0.08, 0.28)) for _ in range(55)]


def draw_bg(c, t, top=NAVY, bot=DEEP, glow_col=BLUE, glow_y=900, glow_a=0.55):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([(0, 0), (0, H)], [hx(top), hx(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    pulse = 1 + 0.06 * math.exp(-((t / BEAT) % 1) * 5)
    glow(c, CX, glow_y, 900 * pulse, glow_col, glow_a)
    for x, y, r, sp, ph, a in BUBBLES:
        yy = (y - t * sp) % (H + 80) - 40
        xx = x + 18 * math.sin(t * 1.3 + ph)
        c.drawCircle(xx, yy, r, paint(hx("#BFEFFF", a * 0.6), stroke=2.2))
        c.drawCircle(xx - r * 0.35, yy - r * 0.35, r * 0.22, paint(hx("#FFFFFF", a)))
    # soft wave band at the bottom
    for k, (a, amp, yb) in enumerate([(0.10, 26, 1700), (0.14, 20, 1760), (0.2, 14, 1820)]):
        wp = skia.Path()
        wp.moveTo(0, H)
        for x in range(0, W + 40, 40):
            wp.lineTo(x, yb + amp * math.sin(x / 140 + t * (1.5 + k * 0.6) + k))
        wp.lineTo(W, H)
        wp.close()
        c.drawPath(wp, paint(hx(CYAN, a)))


def shake(t):
    dx = dy = 0.0
    for h in HITS:
        if 0 <= t - h < 0.45:
            k = math.exp(-(t - h) * 9) * 22
            dx += k * math.sin((t - h) * 95)
            dy += k * math.cos((t - h) * 77)
    return dx, dy


def flash(c, t, times, d=0.18, a0=0.85):
    for t0 in times:
        if 0 <= t - t0 < d:
            c.drawRect(skia.Rect.MakeWH(W, H), paint(hx(WHITE, a0 * (1 - (t - t0) / d))))


def slam_text(c, s, y, size, t, t0, colr=WHITE, stroke_col=INK, maxw=980):
    """word that slams in from big to normal"""
    if t < t0:
        return
    k = prog(t, t0, 0.22)
    sc = 1 + 1.6 * (1 - eo(k))
    size = fit_size(s, size, maxw)
    c.save()
    c.translate(CX, y - size * 0.35)
    c.scale(sc, sc)
    text(c, s, 0, size * 0.35, size, colr, stroke=size * 0.09, stroke_col=stroke_col, alpha=eo(k))
    c.restore()


# ------------------------------------------------------------------ scenes
def faucet(c, x, y, s, t, weak=True):
    """simple chrome tap; drops fall from the spout"""
    g = skia.Paint(AntiAlias=True)
    g.setShader(skia.GradientShader.MakeLinear([(0, y - 60 * s), (0, y + 60 * s)],
                                              [hx("#F4F7FA"), hx("#8D99A6"), hx("#DDE3E8")]))
    rrect(c, x - 330 * s, y - 34 * s, 330 * s, 68 * s, 16 * s, g)           # pipe from wall
    rrect(c, x - 40 * s, y - 34 * s, 150 * s, 68 * s, 30 * s, g)              # elbow
    rrect(c, x + 46 * s, y - 10 * s, 64 * s, 120 * s, 18 * s, g)              # spout
    rrect(c, x - 60 * s, y - 110 * s, 80 * s, 80 * s, 14 * s, g)              # valve stem
    rrect(c, x - 120 * s, y - 140 * s, 200 * s, 40 * s, 20 * s, paint(hx(RED)))  # handle
    sx, sy = x + 78 * s, y + 110 * s
    period = 0.9 if weak else 0.12
    for i in range(6):
        ph = ((t / period) - i) % 6
        if ph < 1.2:
            yy = sy + 26 * s + (ph ** 2) * 700 * s
            r = 13 * s * (0.5 + 0.5 * min(1, ph * 4))
            c.drawPath(drop_path(sx, yy, r), paint(hx(CYAN, 0.95)))


def s_hook(c, t):
    draw_bg(c, t, "#1A0710", "#3A0C18", RED, 1000, 0.35)
    faucet(c, CX - 40, 380, 1.25, t)
    # red "problem" stamp lines
    if t < b(4):
        slam_text(c, "AIR PAIP", 1020, 230, t, b(0))
        slam_text(c, "LEMAH?", 1250, 250, t, b(1), YELLOW)
        if t > b(2):
            k = eo(prog(t, b(2), 0.3))
            pill(c, CX, 1420, "SHOWER MENITIS JE...", 52, WHITE, INK, alpha=k)
    else:
        slam_text(c, "MANDI", 1020, 230, t, b(4))
        slam_text(c, "TAK PUAS?", 1250, 230, t, b(5), YELLOW)
        if t > b(6):
            k = eo(prog(t, b(6), 0.3))
            pill(c, CX, 1420, "TEKANAN AIR RENDAH?", 52, RED, WHITE, alpha=k)
    # cracked warning icon
    k = pop(t, b(0.5))
    if k > 0:
        c.save()
        c.translate(890, 700)
        c.scale(k, k)
        c.rotate(12 * math.sin(t * 9))
        tri = skia.Path()
        tri.moveTo(0, -80)
        tri.lineTo(80, 60)
        tri.lineTo(-80, 60)
        tri.close()
        c.drawPath(tri, paint(hx(YELLOW)))
        c.drawPath(tri, paint(hx(INK), stroke=10))
        text(c, "!", 0, 45, 100, INK, "black", shadow=False)
        c.restore()


def s_reveal(c, t):
    t0 = b(8)
    draw_bg(c, t, NAVY, "#0A4C8C", CYAN, 980, 0.6)
    lt = t - t0
    rays(c, CX, 980, 18, 1100, lt * 25, "#9BE7FF", 0.35 * eo(prog(t, t0, 0.5)))
    # ripple rings
    for i in range(4):
        ph = (lt * 0.8 + i / 4) % 1
        c.drawOval(skia.Rect.MakeXYWH(CX - 520 * ph, 1260 - 90 * ph, 1040 * ph, 180 * ph),
                   paint(hx("#BFEFFF", 0.5 * (1 - ph)), stroke=5))
    slam_text(c, "MASALAH", 300, 190, t, t0, WHITE)
    slam_text(c, "SELESAI!", 500, 220, t, t0 + BEAT, YELLOW)
    k = pop(t, t0 + 2 * BEAT, 0.5)
    if k > 0:
        fl = 14 * math.sin(lt * 2.4)
        glow(c, CX, 980, 520, "#FFFFFF", 0.35)
        draw_img(c, IMG["pump280"], CX, 980 + fl, w=900 * k, rot=-4 + 3 * math.sin(lt * 1.7))
        # sparkles
        for i, (sx, sy) in enumerate([(230, 760), (850, 820), (300, 1180), (880, 1150)]):
            a = 0.5 + 0.5 * math.sin(lt * 6 + i * 1.7)
            sparkle(c, sx, sy, 34 * k, a)
    k = eo(prog(t, t0 + 4 * BEAT, 0.35))
    if k > 0:
        y = 1440 + 120 * (1 - k)
        rrect(c, 60, y - 100, 960, 250, 36, paint(hx(YELLOW, k)))
        text(c, "AUTOMATIC WATER", CX, y + 2, 92, INK, alpha=k, shadow=False)
        text(c, "BOOSTER PUMP", CX, y + 110, 110, BLUE, alpha=k, shadow=False)
    flash(c, t, [t0])


def sparkle(c, x, y, r, a):
    p = skia.Path()
    for i in range(8):
        ang = math.pi * i / 4
        rr = r if i % 2 == 0 else r * 0.22
        px, py = x + rr * math.cos(ang), y + rr * math.sin(ang)
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    c.drawPath(p, paint(hx(WHITE, a)))


# --- footage
_FRAMES = {}


def clip_frame(i, t):
    st, en, _ = CLIP_T[i]
    d = os.path.join(BUILD, f"clip{i}")
    n = len([f for f in os.listdir(d) if f.endswith(".jpg")]) if i not in _FRAMES else _FRAMES[i][0]
    k = min(n, max(1, int((t - st) * FPS) + 1))
    key = (i, k)
    if i not in _FRAMES or _FRAMES[i][1] != k:
        img = skia.Image.MakeFromEncoded(skia.Data.MakeFromFileName(os.path.join(d, f"{k:04d}.jpg")))
        _FRAMES[i] = (n, k, img)
    return _FRAMES[i][2], key


def s_footage(c, t):
    c.clear(hx(INK))
    idx = next(i for i, (st, en, _) in enumerate(CLIP_T) if t < en or i == len(CLIP_T) - 1)
    st, en, _ = CLIP_T[idx]
    img, _ = clip_frame(idx, t)
    lt = t - st
    z = 1.06 + 0.05 * (lt / (en - st))                      # slow push-in
    k_in = eo(prog(t, st, 0.2))
    z += 0.12 * (1 - k_in)
    c.save()
    c.translate(CX, H / 2)
    c.scale(z, z)
    c.drawImageRect(img, skia.Rect.MakeXYWH(-W / 2, -H / 2, W, H), SAMP)
    c.restore()
    # vignette + bottom gradient for captions
    vp = skia.Paint()
    vp.setShader(skia.GradientShader.MakeRadial((CX, H / 2), 1250, [hx(INK, 0), hx(INK, 0.55)], [0.55, 1.0]))
    c.drawRect(skia.Rect.MakeWH(W, H), vp)
    gp = skia.Paint()
    gp.setShader(skia.GradientShader.MakeLinear([(0, 1050), (0, 1700)], [hx(INK, 0), hx(INK, 0.75)]))
    c.drawRect(skia.Rect.MakeXYWH(0, 1050, W, 650), gp)
    # top badge
    rrect(c, 60, 150, 500, 92, 46, paint(hx(RED)))
    dot_a = 0.4 + 0.6 * (math.sin(t * 7) > 0)
    c.drawCircle(112, 196, 16, paint(hx(WHITE, dot_a)))
    text(c, "VIDEO SEBENAR", 335, 214, 50, WHITE, "black", shadow=False)
    # step counter
    text(c, f"{idx + 1}/{len(CLIPS)}", 1010, 216, 56, WHITE, "black", align="r")
    # caption
    l1, l2 = CLIPS[idx][2], CLIPS[idx][3]
    k1 = pop(t, st + 0.05, 0.3)
    k2 = eo(prog(t, st + 0.25, 0.3))
    if k1 > 0:
        s1 = fit_size(l1, 120, 900)
        w1 = tw(l1, s1) + 70
        c.save()
        c.translate(CX, 1300)
        c.scale(k1, k1)
        c.rotate(-2)
        rrect(c, -w1 / 2, -s1 * 0.72, w1, s1 * 1.35, 24, paint(hx(YELLOW)))
        text(c, l1, 0, s1 * 0.38, s1, INK, shadow=False)
        c.restore()
    if k2 > 0:
        s2 = fit_size(l2, 64, 960, "black")
        text(c, l2, CX, 1475 + 30 * (1 - k2), s2, WHITE, "black", stroke=12, alpha=k2)
    if idx == 1:  # little "AUTO" tick when water flows
        ka = pop(t, st + 1.2, 0.4)
        if ka > 0:
            c.save()
            c.translate(880, 560)
            c.scale(ka, ka)
            c.drawCircle(0, 0, 90, paint(hx("#21C55D")))
            check_mark(c, 0, 4, 90, WHITE, 18, prog(t, st + 1.3, 0.3))
            c.restore()
    if idx == 3:  # "STOP" badge
        ka = pop(t, st + 1.0, 0.4)
        if ka > 0:
            c.save()
            c.translate(860, 560)
            c.scale(ka, ka)
            oct_ = skia.Path()
            for i in range(8):
                a = math.radians(22.5 + 45 * i)
                oct_.moveTo(95 * math.cos(a), 95 * math.sin(a)) if i == 0 else \
                    oct_.lineTo(95 * math.cos(a), 95 * math.sin(a))
            oct_.close()
            c.drawPath(oct_, paint(hx(RED)))
            c.drawPath(oct_, paint(hx(WHITE), stroke=8))
            text(c, "STOP", 0, 22, 62, WHITE, "anton", shadow=False)
            c.restore()
    # quick white flash on each cut
    flash(c, t, [s for s, _, _ in CLIP_T[1:]], 0.12, 0.7)


# --- features
FEATURES = [
    ("head", "KEPALA PAM", "TEMBAGA TEBAL", "Kuat & tahan tekanan tinggi"),
    ("pump380", "BADAN", "STAINLESS STEEL", "Kukuh, kemas & tahan lama"),
    ("flowswitch", "FLOW SWITCH", "AUTOMATIK", "Buka paip, pam terus jalan"),
    ("shield", "PERLINDUNGAN", "LEBIH PANAS", "Motor tahan suhu tinggi"),
]


def shield_icon(c, x, y, s, t):
    p = skia.Path()
    p.moveTo(x, y - 230 * s)
    p.cubicTo(x + 120 * s, y - 170 * s, x + 200 * s, y - 175 * s, x + 200 * s, y - 175 * s)
    p.cubicTo(x + 200 * s, y + 40 * s, x + 150 * s, y + 170 * s, x, y + 250 * s)
    p.cubicTo(x - 150 * s, y + 170 * s, x - 200 * s, y + 40 * s, x - 200 * s, y - 175 * s)
    p.cubicTo(x - 200 * s, y - 175 * s, x - 120 * s, y - 170 * s, x, y - 230 * s)
    p.close()
    g = skia.Paint(AntiAlias=True)
    g.setShader(skia.GradientShader.MakeLinear([(x, y - 230 * s), (x, y + 250 * s)], [hx("#36D27A"), hx("#0E8F4A")]))
    c.drawPath(p, paint(hx("#000000", 0.35), blur=30))
    c.drawPath(p, g)
    c.drawPath(p, paint(hx(WHITE), stroke=14 * s))
    # thermometer
    rrect(c, x - 26 * s, y - 140 * s, 52 * s, 220 * s, 26 * s, paint(hx(WHITE)))
    c.drawCircle(x, y + 100 * s, 50 * s, paint(hx(WHITE)))
    lvl = 0.35 + 0.25 * math.sin(t * 3)
    rrect(c, x - 13 * s, y + 60 * s - 180 * s * lvl, 26 * s, 180 * s * lvl + 40 * s, 13 * s, paint(hx(RED)))
    c.drawCircle(x, y + 100 * s, 34 * s, paint(hx(RED)))


def s_features(c, t):
    draw_bg(c, t, NAVY, "#073E73", CYAN, 860, 0.5)
    i = max(j for j, ft in enumerate(FEATURE_T) if t >= ft)
    st = FEATURE_T[i]
    lt = t - st
    k_in = eo(prog(t, st, 0.32))
    off = (1 - k_in) * W
    key, l1, l2, sub = FEATURES[i]
    # header
    pill(c, CX, 190, "KELEBIHAN PRODUK", 46, YELLOW, INK)
    # progress dots
    for j in range(4):
        x = CX - 90 + j * 60
        c.drawCircle(x, 300, 14 if j == i else 10, paint(hx(YELLOW if j <= i else WHITE, 1 if j <= i else 0.35)))
    c.save()
    c.translate(off, 0)
    # number
    text(c, f"0{i + 1}", 150, 560, 150, CYAN, alpha=0.9)
    # circle stage
    cy = 860
    glow(c, CX, cy, 520, "#FFFFFF", 0.25)
    c.drawCircle(CX, cy, 380, paint(hx("#FFFFFF", 0.95)))
    c.drawCircle(CX, cy, 380, paint(hx(CYAN), stroke=10))
    arc = skia.Path()
    arc.addArc(skia.Rect.MakeXYWH(CX - 420, cy - 420, 840, 840), lt * 120, 80)
    c.drawPath(arc, paint(hx(YELLOW), stroke=12))
    arc2 = skia.Path()
    arc2.addArc(skia.Rect.MakeXYWH(CX - 420, cy - 420, 840, 840), lt * 120 + 180, 80)
    c.drawPath(arc2, paint(hx(YELLOW), stroke=12))
    fl = 10 * math.sin(lt * 3)
    kz = pop(t, st + 0.1, 0.45)
    if key == "shield":
        shield_icon(c, CX, cy + fl, 1.0 * kz, t)
    else:
        sizes = {"head": 560, "pump380": 640, "flowswitch": 380}
        draw_img(c, IMG[key], CX, cy + fl, w=sizes[key] * max(kz, 0.01), shadow=False)
    # titles
    ka = eo(prog(t, st + 0.25, 0.3))
    s1 = fit_size(l1, 110, 940)
    text(c, l1, CX, 1400, s1, WHITE, stroke=10, alpha=ka)
    kb = pop(t, st + 0.4, 0.35)
    if kb > 0:
        s2 = fit_size(l2, 140, 960)
        c.save()
        c.translate(CX, 1545)
        c.scale(kb, kb)
        text(c, l2, 0, 0, s2, YELLOW, stroke=12)
        c.restore()
    kc = eo(prog(t, st + 0.6, 0.3))
    if kc > 0:
        check_mark(c, 160, 1622, 44, "#21C55D", 12, kc)
        text(c, sub, 200 + 20 * (1 - kc), 1640, fit_size(sub, 50, 800, "bold"), WHITE, "bold", align="l", alpha=kc)
    c.restore()


# --- models
MODELS = [
    ("pump210", "210W", "RGB15-10", "12 L/min", "10 m", "0.4 A"),
    ("pump280", "280W", "RGB15-15", "15 L/min", "15 m", "0.6 A"),
    ("pump380", "380W", "RGB15-20", "18 L/min", "20 m", "1.2 A"),
]


def s_models(c, t):
    t0 = b(60)
    draw_bg(c, t, NAVY, "#073E73", BLUE, 900, 0.45)
    slam_text(c, "3 PILIHAN KUASA", 230, 120, t, t0, WHITE)
    k = eo(prog(t, t0 + 0.3, 0.3))
    text(c, "Pilih ikut keperluan rumah anda", CX, 320, 48, YELLOW, "bold", alpha=k)
    for i, (img, watt, code, flow, head, amp) in enumerate(MODELS):
        st = MODEL_T[i]
        if t < st:
            continue
        ki = eo(prog(t, st, 0.35))
        y = 390 + i * 400
        x = 50 + (1 - ki) * (W if i % 2 == 0 else -W)
        c.save()
        c.translate(x, y)
        rrect(c, 8, 14, 940, 360, 36, paint(hx("#000000", 0.35), blur=18))
        rrect(c, 0, 0, 940, 360, 36, paint(hx(WHITE)))
        rrect(c, 0, 0, 380, 360, 36, paint(hx("#E8F6FF")))
        c.drawRect(skia.Rect.MakeXYWH(340, 0, 40, 360), paint(hx("#E8F6FF")))
        fl = 6 * math.sin((t - st) * 3 + i)
        draw_img(c, IMG[img], 190, 185 + fl, w=340, shadow=False)
        text(c, watt, 410, 130, 120, BLUE, align="l", shadow=False)
        text(c, code, 905, 70, 34, "#7A8796", "bold", align="r", shadow=False)
        rows = [("Aliran maks", flow), ("Head maks", head), ("Arus", amp)]
        for r, (lab, val) in enumerate(rows):
            kr = eo(prog(t, st + 0.25 + r * 0.12, 0.25))
            yy = 200 + r * 54
            text(c, lab, 412, yy, 36, "#4A5868", "bold", align="l", alpha=kr, shadow=False)
            text(c, val, 905, yy, 40, INK, "black", align="r", alpha=kr, shadow=False)
        c.restore()
    kf = eo(prog(t, b(68), 0.35))
    if kf > 0:
        pill(c, CX, 1640, "SEMUA MODEL: SAMBUNGAN 20MM (½\")", 42, YELLOW, INK, alpha=kf)


# --- box
BOX = [("flowswitch", "Flow switch"), ("joint", "Sambungan"), ("gasket", "Getah kalis air")]


def s_box(c, t):
    t0 = b(76)
    draw_bg(c, t, NAVY, "#0A4C8C", CYAN, 900, 0.5)
    slam_text(c, "DALAM KOTAK", 300, 150, t, t0)
    k = eo(prog(t, t0 + 0.3, 0.3))
    text(c, "Siap untuk dipasang!", CX, 420, 56, YELLOW, "xbold", alpha=k)
    kp = pop(t, t0 + 0.2, 0.45)
    if kp > 0:
        draw_img(c, IMG["pump380"], CX, 760, w=700 * kp)
        text(c, "+", CX, 1150, 140, YELLOW, alpha=min(1, kp))
    for i, (img, lab) in enumerate(BOX):
        st = BOX_T[i]
        ki = pop(t, st, 0.4)
        if ki <= 0:
            continue
        x = 210 + i * 330
        y = 1330
        c.save()
        c.translate(x, y)
        c.scale(ki, ki)
        c.drawCircle(0, 0, 140, paint(hx(WHITE)))
        c.drawCircle(0, 0, 140, paint(hx(CYAN), stroke=8))
        im = IMG[img]
        sc = 170 / max(im.width(), im.height())
        draw_img(c, im, 0, 0, w=im.width() * sc, shadow=False)
        c.restore()
        text(c, lab, x, 1530, fit_size(lab, 44, 300, "xbold"), WHITE, "xbold", alpha=min(1, ki))


# --- cta
def s_cta(c, t):
    t0 = b(84)
    draw_bg(c, t, "#062A55", "#0A6FD6", "#9BE7FF", 860, 0.5)
    lt = t - t0
    rays(c, CX, 900, 20, 1200, lt * 20, "#FFFFFF", 0.22)
    slam_text(c, "AIR LAJU,", 270, 170, t, t0, WHITE)
    slam_text(c, "MANDI PUAS!", 470, 190, t, t0 + BEAT, YELLOW)
    # lineup
    for i, (img, dx, dy, w, d) in enumerate([("pump210", -250, 930, 560, 0.5), ("pump280", 250, 930, 560, 0.62),
                                             ("pump380", 0, 1010, 700, 0.75)]):
        k = pop(t, t0 + d, 0.45)
        if k > 0:
            fl = 8 * math.sin(lt * 2.5 + i)
            draw_img(c, IMG[img], CX + dx, dy + fl, w=w * k)
    # button
    kb = pop(t, b(88), 0.4)
    if kb > 0:
        beat = math.exp(-((t / BEAT) % 1) * 6)
        sc = kb * (1 + 0.05 * beat)
        c.save()
        c.translate(CX, 1370)
        c.scale(sc, sc)
        glow(c, 0, 0, 520, YELLOW, 0.35 + 0.2 * beat)
        rrect(c, -430, -95, 860, 190, 95, paint(hx("#000000", 0.4), blur=20))
        rrect(c, -430, -105, 860, 190, 95, paint(hx(YELLOW)))
        text(c, "ORDER SEKARANG!", 0, 28, 96, INK, shadow=False)
        c.restore()
        # tapping hand (circle cursor)
        ph = (lt * 1.2) % 1
        c.drawCircle(880, 1440, 40 + 30 * ph, paint(hx(WHITE, 0.8 * (1 - ph)), stroke=6))
        c.drawCircle(880, 1440, 26, paint(hx(WHITE, 0.9)))
    kt = eo(prog(t, b(89), 0.4))
    if kt > 0:
        text(c, "PM kami atau tekan link untuk tempah", CX, 1560, 46, WHITE, "bold", alpha=kt)
    flash(c, t, [t0, b(88)], 0.15, 0.6)


SCENE_FN = {"hook": s_hook, "reveal": s_reveal, "footage": s_footage, "features": s_features,
            "models": s_models, "box": s_box, "cta": s_cta}


def draw_frame(c, frame):
    t = frame / FPS
    name = next(n for n, st, en in SCENES if t < en or n == "cta")
    dx, dy = shake(t)
    c.save()
    c.translate(dx, dy)
    if dx or dy:
        c.scale(1.03, 1.03)
        c.translate(-W * 0.015, -H * 0.015)
    SCENE_FN[name](c, t)
    c.restore()


def render_range(args):
    f0, f1, path = args
    surf = skia.Surface(W, H)
    proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                             "medium", "-crf", "14", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        with surf as c:
            c.clear(hx(INK))
            draw_frame(c, f)
        proc.stdin.write(surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType).tobytes())
    proc.stdin.close()
    proc.wait()
    return path


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        surf = skia.Surface(W, H)
        with surf as c:
            c.clear(hx(INK))
            draw_frame(c, int(round(float(sys.argv[2]) * FPS)))
        surf.makeImageSnapshot().save(sys.argv[3], skia.kPNG)
        return
    nproc = os.cpu_count() or 4
    step = math.ceil(NFRAMES / nproc)
    jobs = [(i, min(NFRAMES, i + step), os.path.join(BUILD, f"_part{k}.mp4"))
            for k, i in enumerate(range(0, NFRAMES, step))]
    with Pool(len(jobs)) as p:
        parts = p.map(render_range, jobs)
    lst = os.path.join(BUILD, "_parts.txt")
    with open(lst, "w") as fh:
        fh.writelines(f"file '{os.path.basename(x)}'\n" for x in parts)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    os.path.join(BUILD, "video_only.mp4")], check=True)
    for x in parts:
        os.remove(x)
    os.remove(lst)
    print("frames:", NFRAMES)


if __name__ == "__main__":
    main()
