#!/usr/bin/env python3
"""Render the Kaaf (Ahmed Al Maghribi) promo video for Shopee Video: 1080x1920, 30 fps, 20 s.

Theme: "baru lepas mandi" -- shower streaks, steam, soap bubbles, droplets on the bottle,
steam-wipe transitions.

    python3 kaaf/video/render.py                    # full render -> kaaf/output/_video_only.mp4
    python3 kaaf/video/render.py --still 5.0 a.png  # one frame, for checking
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
import skia
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
KAAF = os.path.dirname(HERE)
REPO = os.path.dirname(KAAF)
W, H, FPS = 1080, 1920, 30
DUR = 20.0
NFRAMES = int(round(DUR * FPS))
CX = W / 2

# Scene start times (s). Sound design (sound.py) uses the same numbers.
T_HOOK, T_REVEAL, T_NOTES, T_VIBE, T_CTA = 0.0, 3.2, 6.5, 12.5, 16.0
CARD_T = (7.0, 8.7, 10.4)
CHIP_T = (13.9, 14.2, 14.5, 14.8)


# ------------------------------------------------------------------ colours / easing
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def col(h, a=1.0):
    r, g, b = hx(h) if isinstance(h, str) else h
    return skia.ColorSetARGB(int(255 * max(0, min(1, a))), int(r), int(g), int(b))


NAVY, ROYAL, SKY, PALE, WHITE = "#0B2457", "#2F64C8", "#9CC7F2", "#EAF4FF", "#FFFFFF"
GOLD, GOLD_HI, GOLD_LO, ORANGE = "#E2B54A", "#FFF1B8", "#A8761C", "#EE4D2D"


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, t0, d):
    return clamp((t - t0) / d) if d > 0 else float(t >= t0)


def eo(x):
    return 1 - (1 - x) ** 3


def eio(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eob(x, s=1.7):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def pop(t, t0, d=0.45):
    return eob(prog(t, t0, d)) if t >= t0 else 0.0


def lerp(a, b, f):
    return a + (b - a) * f


def window(t, t0, t1, fi=0.3, fo=0.3):
    """1 inside [t0, t1], eased fade in/out."""
    return eo(prog(t, t0, fi)) * (1 - eio(prog(t, t1 - fo, fo)))


# ------------------------------------------------------------------ assets
FONTS = os.path.join(REPO, "video", "fonts")
TF = {k: skia.Typeface.MakeFromFile(os.path.join(FONTS, v)) for k, v in {
    "anton": "Anton-Regular.ttf", "black": "Poppins-Black.ttf",
    "xb": "Poppins-ExtraBold.ttf", "bold": "Poppins-Bold.ttf"}.items()}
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


def load_img(path):
    a = np.asarray(Image.open(path).convert("RGBA")).copy()
    return skia.Image.fromarray(a, colorType=skia.kRGBA_8888_ColorType)


BOTTLE = load_img(os.path.join(HERE, "bottle.png"))
BOX = load_img(os.path.join(HERE, "box.png"))
# Brush-stroke texture from the lower part of the box (below the label) for the background.
_boxa = np.asarray(Image.open(os.path.join(HERE, "box.png")).convert("RGB"))
_bh, _bw = _boxa.shape[:2]
_tex = Image.fromarray(_boxa[int(_bh * 0.50):int(_bh * 0.97), int(_bw * 0.04):int(_bw * 0.96)])
_tex = _tex.resize((W + 200, int((W + 200) * _tex.height / _tex.width)), Image.LANCZOS)
_tex = _tex.resize((_tex.width, H + 300), Image.LANCZOS)  # stretch tall, it is abstract paint
TEX = skia.Image.fromarray(np.asarray(_tex.convert("RGBA")).copy(), colorType=skia.kRGBA_8888_ColorType)

rng = np.random.default_rng(11)
STREAKS = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1900, 2900), rng.uniform(60, 170),
            rng.uniform(1.2, 3.2), rng.uniform(0.15, 0.45)) for _ in range(90)]
BUBBLES = [(rng.uniform(40, W - 40), rng.uniform(0, H + 400), rng.uniform(10, 42), rng.uniform(55, 130),
            rng.uniform(0, 6.28), rng.uniform(0.6, 1.4)) for _ in range(30)]
STEAM = [(rng.uniform(-100, W + 100), rng.uniform(0, 1), rng.uniform(220, 420), rng.uniform(0.03, 0.06),
          rng.uniform(0, 6.28)) for _ in range(16)]
DROPS = [(rng.uniform(0.15, 0.85), rng.uniform(0.40, 0.92), rng.uniform(5, 13), rng.uniform(0.004, 0.03))
         for _ in range(22)]


# ------------------------------------------------------------------ drawing helpers
def paint(c, a=1.0, style=None, w=None, blur=None):
    p = skia.Paint(AntiAlias=True, Color=col(c, a))
    if style == "stroke":
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(w or 2)
        p.setStrokeCap(skia.Paint.kRound_Cap)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def text_w(s, f):
    return f.measureText(s)


def fit(name, s, size, maxw):
    while size > 20 and text_w(s, font(name, size)) > maxw:
        size -= 1
    return font(name, size)


def draw_text(c, s, x, y, f, color=WHITE, a=1.0, align="c", shadow=0.35, shader=None, outline=None):
    w = text_w(s, f)
    x0 = x - w / 2 if align == "c" else x if align == "l" else x - w
    if shadow and a > 0:
        c.drawString(s, x0, y + f.getSize() * 0.06, f, paint(NAVY, a * shadow, blur=f.getSize() * 0.08))
    if outline:
        oc, ow = outline
        p = paint(oc, a, "stroke", ow)
        p.setStrokeJoin(skia.Paint.kRound_Join)
        c.drawString(s, x0, y, f, p)
    p = paint(color, a)
    if shader is not None:
        p.setShader(shader)
        p.setAlphaf(clamp(a))
    c.drawString(s, x0, y, f, p)
    return w


def gold_shader(x0, x1, t, speed=0.6):
    """Gold gradient with a bright band sweeping across."""
    ph = (t * speed) % 1.6 - 0.3
    stops = [0, clamp(ph - 0.12), clamp(ph), clamp(ph + 0.12), 1]
    cols = [col(GOLD), col(GOLD), col(GOLD_HI), col(GOLD), col(GOLD_LO)]
    return skia.GradientShader.MakeLinear([(x0, 0), (x1, 0)], cols, stops)


def rrect(c, x, y, w, h, r, p):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r), p)


def draw_image(c, img, cx, cy, h, a=1.0, rot=0.0):
    w = h * img.width() / img.height()
    c.save()
    c.translate(cx, cy)
    if rot:
        c.rotate(rot)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(clamp(a))
    c.drawImageRect(img, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), SAMP, p)
    c.restore()
    return w


def glow(c, x, y, r, color, a):
    sh = skia.GradientShader.MakeRadial((x, y), r, [col(color, a), col(color, a * 0.35), col(color, 0)],
                                        [0, 0.45, 1])
    p = skia.Paint(AntiAlias=True)
    p.setShader(sh)
    c.drawCircle(x, y, r, p)


# ------------------------------------------------------------------ shower elements
def background(c, t):
    sh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [col("#08204F"), col("#1C4C9E"), col("#6FA8E6")],
                                        [0, 0.55, 1])
    p = skia.Paint()
    p.setShader(sh)
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(0.32)
    p.setBlendMode(skia.BlendMode.kScreen)
    c.drawImageRect(TEX, skia.Rect.MakeXYWH(-100 + 40 * math.sin(t * 0.3), -150 - t * 6, W + 200, H + 300),
                    SAMP, p)
    # vignette
    sh = skia.GradientShader.MakeRadial((CX, H * 0.45), H * 0.75, [col("#000000", 0), col("#020A1E", 0.55)],
                                        [0.5, 1])
    p = skia.Paint()
    p.setShader(sh)
    c.drawRect(skia.Rect.MakeWH(W, H), p)


def shower(c, t, k):
    """Falling shower water streaks; k = intensity 0..1."""
    if k <= 0:
        return
    for x, y0, v, ln, w, a in STREAKS:
        y = (y0 + v * t) % (H + ln) - ln
        xx = x - 0.08 * y  # slight slant
        sh = skia.GradientShader.MakeLinear([(xx, y), (xx - 0.08 * ln, y + ln)],
                                            [col(WHITE, 0), col(WHITE, a * k)], None)
        p = skia.Paint(AntiAlias=True, StrokeWidth=w, Style=skia.Paint.kStroke_Style)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setShader(sh)
        c.drawLine(xx, y, xx - 0.08 * ln, y + ln, p)
    # splash dots at the bottom
    for i in range(14):
        ph = (t * 2.3 + i * 0.37) % 1.0
        x = (i * 173.3) % W
        r = 4 + 26 * ph
        c.drawCircle(x, H - 60 - 30 * math.sin(i), r, paint(WHITE, 0.35 * (1 - ph) * k, "stroke", 2))


def steam(c, t, k):
    if k <= 0:
        return
    for x, f0, r, v, ph in STEAM:
        f = (f0 + t * v) % 1.0
        y = H + r - f * (H + 2 * r)
        a = 0.16 * math.sin(math.pi * f) * k
        c.drawCircle(x + 60 * math.sin(t * 0.5 + ph), y, r * (0.8 + 0.5 * f), paint(WHITE, a, blur=r * 0.45))


def bubble(c, x, y, r, a=1.0, hue=0.0):
    c.drawCircle(x, y, r, paint(WHITE, 0.07 * a))
    c.drawCircle(x, y, r, paint(WHITE, 0.6 * a, "stroke", max(1.5, r * 0.07)))
    # iridescent rim
    tint = "#FF9FD8" if math.sin(hue) > 0 else "#8FF0FF"
    c.drawArc(skia.Rect.MakeXYWH(x - r * 0.9, y - r * 0.9, r * 1.8, r * 1.8), 20 + hue * 30, 110, False,
              paint(tint, 0.45 * a, "stroke", max(1.2, r * 0.08)))
    c.drawArc(skia.Rect.MakeXYWH(x - r * 0.62, y - r * 0.62, r * 1.24, r * 1.24), 200, 55, False,
              paint(WHITE, 0.9 * a, "stroke", max(1.5, r * 0.12)))


def bubbles(c, t, k):
    if k <= 0:
        return
    for x, y0, r, v, ph, s in BUBBLES:
        y = (y0 - v * t) % (H + 400) - 100
        xx = x + 22 * math.sin(t * s * 1.6 + ph)
        bubble(c, xx, y, r, k, ph + t)


def steam_wipe(c, t, t_mid, d=0.7):
    """White steam fog that rolls up the screen around a scene change."""
    f = prog(t, t_mid - d, 2 * d)
    if f <= 0 or f >= 1:
        return
    a = math.sin(math.pi * f)
    yc = lerp(H + 300, -300, eio(f))
    for i in range(9):
        x = (i + 0.5) * W / 9 + 40 * math.sin(i * 1.7)
        c.drawCircle(x, yc + 90 * math.sin(i * 2.3), 360, paint(PALE, 0.75 * a, blur=120))
    c.drawRect(skia.Rect.MakeWH(W, H), paint(PALE, 0.55 * a ** 2))


def droplets(c, cx, cy, h, t, a=1.0):
    """Condensation drops sliding down the bottle glass."""
    w = h * BOTTLE.width() / BOTTLE.height()
    for fx, fy, r, v in DROPS:
        yy = (fy + v * t) % 0.98
        if yy < 0.38:
            continue
        x = cx + (fx - 0.5) * w * 0.85
        y = cy + (yy - 0.5) * h
        rr = r * h / 1000
        c.drawOval(skia.Rect.MakeXYWH(x - rr, y - rr * 1.25, 2 * rr, 2.5 * rr), paint("#CFE6FF", 0.55 * a))
        c.drawOval(skia.Rect.MakeXYWH(x - rr, y - rr * 1.25, 2 * rr, 2.5 * rr), paint(WHITE, 0.6 * a, "stroke", 1.2))
        c.drawCircle(x - rr * 0.35, y - rr * 0.5, rr * 0.3, paint(WHITE, 0.95 * a))
        if v > 0.02:  # trail
            c.drawLine(x, y - rr * 1.3, x, y - rr * 6, paint(WHITE, 0.18 * a, "stroke", rr * 0.6))


def ripples(c, x, y, t, t0, a=1.0):
    for i in range(3):
        f = prog(t, t0 + i * 0.15, 1.1)
        if 0 < f < 1:
            c.drawOval(skia.Rect.MakeXYWH(x - 380 * eo(f), y - 70 * eo(f), 760 * eo(f), 140 * eo(f)),
                       paint(WHITE, 0.6 * (1 - f) * a, "stroke", 4))


# ------------------------------------------------------------------ icons for the note cards
def icon_watermelon(c, x, y, s):
    r = 52 * s
    rect = skia.Rect.MakeXYWH(x - r, y - r * 0.75, 2 * r, 2 * r)
    c.drawArc(rect, 0, 180, True, paint("#3FA34D"))
    rect2 = skia.Rect.MakeXYWH(x - r * 0.86, y - r * 0.75 + r * 0.06, 1.72 * r, 1.72 * r)
    c.drawArc(rect2, 0, 180, True, paint("#E9F7D9"))
    rect3 = skia.Rect.MakeXYWH(x - r * 0.76, y - r * 0.75 + r * 0.14, 1.52 * r, 1.52 * r)
    c.drawArc(rect3, 0, 180, True, paint("#FF4F6A"))
    for ang, rad in [(35, 0.42), (70, 0.5), (110, 0.5), (145, 0.42), (90, 0.25)]:
        sx = x + math.cos(math.radians(ang)) * r * rad
        sy = y + r * 0.14 + math.sin(math.radians(ang)) * r * rad
        c.drawOval(skia.Rect.MakeXYWH(sx - 3.5 * s, sy - 5.5 * s, 7 * s, 11 * s), paint("#2A1A1A"))
    # little orange slice behind
    ox, oy, orr = x + r * 0.62, y - r * 0.62, r * 0.42
    c.drawCircle(ox, oy, orr, paint("#FF9F1C"))
    c.drawCircle(ox, oy, orr * 0.82, paint("#FFD07A"))
    for k in range(6):
        a = math.radians(k * 60)
        c.drawLine(ox, oy, ox + math.cos(a) * orr * 0.8, oy + math.sin(a) * orr * 0.8, paint("#FFF4DD", 1, "stroke", 2 * s))


def icon_lotus(c, x, y, s):
    r = 50 * s
    for ang, ln, colr in [(-60, 0.85, "#F6A9C9"), (60, 0.85, "#F6A9C9"), (-30, 1.0, "#FFC3DA"),
                          (30, 1.0, "#FFC3DA"), (0, 1.1, "#FFD9E8")]:
        c.save()
        c.translate(x, y + r * 0.45)
        c.rotate(ang)
        c.drawOval(skia.Rect.MakeXYWH(-r * 0.24, -r * ln, r * 0.48, r * ln), paint(colr))
        c.drawOval(skia.Rect.MakeXYWH(-r * 0.24, -r * ln, r * 0.48, r * ln), paint("#E07AA6", 0.8, "stroke", 1.5 * s))
        c.restore()
    c.drawOval(skia.Rect.MakeXYWH(x - r * 0.75, y + r * 0.38, r * 1.5, r * 0.3), paint("#5DB075"))
    c.drawCircle(x, y + r * 0.2, r * 0.13, paint("#FFD34D"))


def icon_musk(c, x, y, s):
    # soft cloud + bubbles = clean musk
    for dx, dy, rr in [(-22, 10, 26), (0, -6, 32), (24, 10, 25), (0, 16, 26)]:
        c.drawCircle(x + dx * s, y + dy * s, rr * s, paint(WHITE))
    c.drawCircle(x, y + 2 * s, 34 * s, paint("#BFD9F5", 0.0))
    for dx, dy, rr in [(-30, -34, 11), (32, -30, 8), (36, 30, 7)]:
        bubble(c, x + dx * s, y + dy * s, rr * s, 1.0, 1.0)
    c.drawLine(x - 20 * s, y + 4 * s, x + 20 * s, y + 4 * s, paint("#7FA9D9", 0.0, "stroke", 2))


CARDS = [
    ("NOTA PERMULAAN", "SEGAR BERBUAH", "Tembikai • Oren Sicily • Beri Merah", icon_watermelon),
    ("NOTA TENGAH", "BUNGA BERSIH", "Lotus • Melati • Lily", icon_lotus),
    ("NOTA AKHIR", "BAU KULIT BERSIH", "White Musk • Ambroxan • Cendana", icon_musk),
]


def note_card(c, i, y, t):
    t0 = CARD_T[i]
    f = pop(t, t0, 0.55)
    if f <= 0:
        return
    side = -1 if i % 2 == 0 else 1
    x = 110 + side * (1 - f) * 900
    a = clamp(prog(t, t0, 0.25))
    cw, ch = 860, 215
    rrect(c, x + 6, y + 14, cw, ch, 40, paint("#031233", 0.35 * a, blur=18))
    rrect(c, x, y, cw, ch, 40, paint(WHITE, 0.94 * a))
    rrect(c, x, y, cw, ch, 40, paint(SKY, 0.9 * a, "stroke", 3))
    # icon disc
    icx, icy = x + 118, y + ch / 2
    bob = math.sin((t - t0) * 3.2) * 4
    c.drawCircle(icx, icy, 82, paint(PALE, a))
    c.drawCircle(icx, icy, 82, paint(SKY, a, "stroke", 3))
    c.save()
    s = eob(prog(t, t0 + 0.15, 0.45))
    c.translate(icx, icy + bob)
    c.scale(s, s)
    CARDS[i][3](c, 0, 0, 1.0)
    c.restore()
    lab, tag, items, _ = CARDS[i]
    tx = x + 232
    lw = draw_text(c, lab, tx, y + 72, font("xb", 30), ROYAL, a, "l", shadow=0)
    tf = font("bold", 24)
    tw = text_w(tag, tf) + 28
    rrect(c, tx + lw + 16, y + 42, tw, 40, 20, paint("#DDEBFF", a))
    draw_text(c, tag, tx + lw + 30, y + 70, tf, ROYAL, a, "l", shadow=0)
    draw_text(c, items, tx, y + 150, fit("xb", items, 44, cw - 260), NAVY, a, "l", shadow=0)


# ------------------------------------------------------------------ scenes
def shower_head(c, t, k):
    """Chrome shower head at the top, spraying a cone of water."""
    if k <= 0:
        return
    hx_, hy = CX, 150
    # spray: dashes travelling down a cone
    for i in range(46):
        ang = math.radians(-26 + 52 * (i / 45))
        for j in range(4):
            f = ((t * 1.6 + j / 4 + i * 0.137) % 1.0)
            d0, d1 = 60 + 1500 * f, 60 + 1500 * f + 70
            x0, y0 = hx_ + math.sin(ang) * d0, hy + math.cos(ang) * d0
            x1, y1 = hx_ + math.sin(ang) * d1, hy + math.cos(ang) * d1
            c.drawLine(x0, y0, x1, y1, paint(WHITE, 0.42 * k * (1 - f), "stroke", 3))
    pipe = skia.Path()
    pipe.moveTo(W + 20, 40)
    pipe.lineTo(hx_ + 90, 40)
    pipe.quadTo(hx_, 40, hx_, 105)
    c.drawPath(pipe, paint("#5E6F86", k, "stroke", 30))
    c.drawPath(pipe, paint("#E8F0FA", k, "stroke", 12))
    sh = skia.GradientShader.MakeLinear([(hx_ - 130, 0), (hx_ + 130, 0)],
                                        [col("#8696AD"), col("#F4F8FF"), col("#9AA9BF")], None)
    p = skia.Paint(AntiAlias=True)
    p.setShader(sh)
    p.setAlphaf(k)
    c.drawOval(skia.Rect.MakeXYWH(hx_ - 130, 100, 260, 70), p)
    c.drawOval(skia.Rect.MakeXYWH(hx_ - 130, 100, 260, 70), paint("#56657C", k, "stroke", 3))
    for i in range(9):
        c.drawCircle(hx_ - 88 + i * 22, 142 + 6 * math.sin(i), 4, paint("#3C4A5E", k))


def s_hook(c, t):
    k = 1 - prog(t, 2.7, 0.8)
    shower(c, t, k * 0.6)
    shower_head(c, t, k)
    lines = [("Nak bau macam", font("xb", 66), WHITE, 0.25, 700),
             ("BARU LEPAS", font("anton", 190), WHITE, 0.65, 900),
             ("MANDI", font("anton", 250), None, 0.95, 1170),
             ("sepanjang hari?", font("xb", 66), WHITE, 1.45, 1310)]
    out = 1 - eio(prog(t, 2.85, 0.4))
    for s, f, colr, t0, y in lines:
        p = pop(t, t0, 0.5)
        if p <= 0:
            continue
        c.save()
        c.translate(CX, y)
        c.scale(p, p)
        if colr is None:
            sh = skia.GradientShader.MakeLinear([(0, -200), (0, 0)], [col(WHITE), col("#9FE3FF")], None)
            draw_text(c, s, 0, 0, f, WHITE, out, shader=sh, outline=(ROYAL, 10))
        else:
            draw_text(c, s, 0, 0, f, colr, out)
        c.restore()
    # drops falling off "MANDI"
    for i in range(5):
        f = prog(t, 1.25 + i * 0.25, 0.9)
        if 0 < f < 1:
            x = CX - 230 + i * 115
            y = 1180 + 400 * f ** 2
            c.drawOval(skia.Rect.MakeXYWH(x - 9, y - 12, 18, 24), paint("#BFE9FF", (1 - f) * out))


def bottle_pos(t):
    """Bottle centre/height across the reveal -> notes -> vibe scenes."""
    rise = eob(prog(t, T_REVEAL + 0.1, 0.9), 1.2)
    cy, h = lerp(1900 + 700, 1010, rise), 860
    m = eio(prog(t, T_NOTES, 0.7))
    return lerp(CX, CX, m), lerp(cy, 1380, m), lerp(h, 420, m)


def s_reveal(c, t):
    cx, cy, h = bottle_pos(t)
    a_out = 1 - prog(t, T_VIBE - 0.4, 0.3)
    gl = eo(prog(t, T_REVEAL + 0.6, 0.8))
    glow(c, cx, cy, 560 * h / 860, "#BFE6FF", 0.55 * gl * a_out)
    # light rays
    if gl > 0:
        c.save()
        c.translate(cx, cy)
        c.rotate(t * 8)
        for i in range(12):
            c.rotate(30)
            pth = skia.Path()
            pth.moveTo(0, 0)
            pth.lineTo(-40, -900)
            pth.lineTo(40, -900)
            pth.close()
            c.drawPath(pth, paint(WHITE, 0.06 * gl * a_out * (1 - prog(t, T_NOTES, 0.5)), blur=10))
        c.restore()
    ripples(c, cx, cy + h / 2 - 10, t, T_REVEAL + 0.75, a_out)
    c.drawOval(skia.Rect.MakeXYWH(cx - h * 0.28, cy + h / 2 - 22, h * 0.56, 44), paint("#020B22", 0.35 * a_out, blur=14))
    draw_image(c, BOTTLE, cx, cy, h, a_out)
    droplets(c, cx, cy, h, t, a_out * eo(prog(t, T_REVEAL + 0.9, 0.6)))
    # title
    ta = eo(prog(t, T_REVEAL + 0.9, 0.5)) * (1 - prog(t, T_NOTES, 0.35))
    if ta > 0:
        f = font("anton", 190)
        w = text_w("KAAF", f)
        yy = 360 + 40 * (1 - ta)
        draw_text(c, "KAAF", CX, yy, f, GOLD, ta, shader=gold_shader(CX - w / 2, CX + w / 2, t), outline=(NAVY, 6))
        draw_text(c, "by Ahmed Al Maghribi", CX, yy + 78, font("bold", 46), WHITE, ta)
        ca = eo(prog(t, T_REVEAL + 1.5, 0.5)) * (1 - prog(t, T_NOTES, 0.35))
        cf = font("xb", 38)
        s = "Eau de Parfum  •  100ml"
        cw = text_w(s, cf) + 70
        rrect(c, CX - cw / 2, 1480, cw, 76, 38, paint(WHITE, 0.92 * ca))
        draw_text(c, s, CX, 1531, cf, NAVY, ca, shadow=0)


def s_notes(c, t):
    a = 1 - prog(t, T_VIBE - 0.3, 0.3)
    f = pop(t, T_NOTES + 0.25, 0.5)
    if f > 0:
        c.save()
        c.translate(CX, 300)
        c.scale(f, f)
        draw_text(c, "BAU DIA MACAM MANA?", 0, 0, font("anton", 104), WHITE, a, outline=(ROYAL, 8))
        c.restore()
    c.saveLayerAlpha(None, int(255 * a))
    for i, y in enumerate((390, 640, 890)):
        note_card(c, i, y, t)
    c.restore()


def s_vibe(c, t):
    t0 = T_VIBE
    a = 1 - prog(t, T_CTA - 0.3, 0.3)
    f1 = pop(t, t0 + 0.15, 0.45)
    if f1 > 0:
        c.save()
        c.translate(CX, 250)
        c.scale(f1, f1)
        draw_text(c, "Vibe dia?", 0, 0, font("xb", 64), "#BFE6FF", a)
        c.restore()
    f2 = pop(t, t0 + 0.45, 0.5)
    if f2 > 0:
        c.save()
        c.translate(CX, 410)
        c.scale(f2, f2)
        sh = skia.GradientShader.MakeLinear([(0, -140), (0, 0)], [col(WHITE), col("#9FE3FF")], None)
        draw_text(c, "BARU LEPAS MANDI", 0, 0, fit("anton", "BARU LEPAS MANDI", 150, 940), WHITE, a,
                  shader=sh, outline=(ROYAL, 9))
        c.restore()
    # bubble burst around the title
    for i in range(12):
        f = prog(t, t0 + 0.6, 1.2)
        if 0 < f < 1:
            ang = i * 30 + 10
            d = 120 + 420 * eo(f)
            bubble(c, CX + math.cos(math.radians(ang)) * d, 360 + math.sin(math.radians(ang)) * d * 0.5,
                   10 + (i % 3) * 7, (1 - f) * a, i)
    # box + bottle
    pa = eo(prog(t, t0 + 0.5, 0.7))
    glow(c, CX, 850, 520, "#BFE6FF", 0.45 * pa * a)
    draw_image(c, BOX, CX - 140 - 60 * (1 - pa), 860 + 40 * math.sin(t * 1.3), 700, pa * a, -6)
    bx, by = CX + 170 + 60 * (1 - pa), 880 + 30 * math.sin(t * 1.3 + 1)
    draw_image(c, BOTTLE, bx, by, 640, pa * a, 4)
    droplets(c, bx, by, 640, t, pa * a)
    chips = ["Segar & Bersih", "Unisex", "Sesuai Cuaca Panas", "Pakai Harian"]
    for i, s in enumerate(chips):
        p = pop(t, CHIP_T[i], 0.4)
        if p <= 0:
            continue
        cxp = CX + (-240 if i % 2 == 0 else 240)
        cyp = 1300 + (i // 2) * 120
        cf = fit("xb", s, 36, 330)
        cw = 440
        c.save()
        c.translate(cxp, cyp)
        c.scale(p, p)
        rrect(c, -cw / 2, -44, cw, 88, 44, paint(WHITE, 0.95 * a))
        c.drawCircle(-cw / 2 + 46, 0, 26, paint("#1FB86A", a))
        ck = skia.Path()
        ck.moveTo(-cw / 2 + 34, 1)
        ck.lineTo(-cw / 2 + 43, 11)
        ck.lineTo(-cw / 2 + 59, -9)
        c.drawPath(ck, paint(WHITE, a, "stroke", 6))
        draw_text(c, s, -cw / 2 + 86 + (cw - 100) / 2 - 10, 13, cf, NAVY, a, shadow=0)
        c.restore()


def s_cta(c, t):
    t0 = T_CTA
    pa = eob(prog(t, t0 + 0.2, 0.8), 1.2)
    glow(c, CX, 820, 600, "#CFEFFF", 0.6 * eo(prog(t, t0 + 0.3, 0.6)))
    c.save()
    c.translate(CX, 820)
    c.rotate(-t * 6)
    for i in range(14):
        c.rotate(360 / 14)
        pth = skia.Path()
        pth.moveTo(0, 0)
        pth.lineTo(-45, -1000)
        pth.lineTo(45, -1000)
        pth.close()
        c.drawPath(pth, paint(WHITE, 0.07 * clamp(pa), blur=10))
    c.restore()
    cy = lerp(1900 + 600, 830, pa) + 12 * math.sin(t * 2)
    draw_image(c, BOTTLE, CX, cy, 760)
    droplets(c, CX, cy, 760, t)
    ta = eo(prog(t, t0 + 0.6, 0.5))
    f = font("anton", 170)
    w = text_w("KAAF", f)
    draw_text(c, "KAAF", CX, 300, f, GOLD, ta, shader=gold_shader(CX - w / 2, CX + w / 2, t), outline=(NAVY, 6))
    draw_text(c, "Ahmed Al Maghribi  •  100ml EDP", CX, 372, font("bold", 40), WHITE, ta)
    la = pop(t, t0 + 1.0, 0.5)
    if la > 0:
        c.save()
        c.translate(CX, 1300)
        c.scale(la, la)
        draw_text(c, "Wangi segar macam baru lepas mandi", 0, 0,
                  fit("xb", "Wangi segar macam baru lepas mandi", 52, 940), WHITE, 1)
        c.restore()
    ba = pop(t, t0 + 1.4, 0.5)
    if ba > 0:
        pulse = 1 + 0.045 * math.sin((t - t0) * 7) * clamp(prog(t, t0 + 1.9, 0.2))
        c.save()
        c.translate(CX, 1420)
        c.scale(ba * pulse, ba * pulse)
        bw, bh = 820, 116
        rrect(c, -bw / 2 + 4, -bh / 2 + 10, bw, bh, 58, paint("#5A1205", 0.45, blur=12))
        sh = skia.GradientShader.MakeLinear([(0, -bh / 2), (0, bh / 2)], [col("#FF7A45"), col(ORANGE)], None)
        p = skia.Paint(AntiAlias=True)
        p.setShader(sh)
        rrect(c, -bw / 2, -bh / 2, bw, bh, 58, p)
        # shine sweep
        sx = -bw / 2 + ((t - t0) * 500 % (bw + 400)) - 200
        c.save()
        c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-bw / 2, -bh / 2, bw, bh), 58, 58), True)
        c.drawRect(skia.Rect.MakeXYWH(sx, -bh, 70, bh * 2), paint(WHITE, 0.35, blur=12))
        c.restore()
        draw_text(c, "TEKAN PRODUK DI BAWAH", 0, 18, font("black", 50), WHITE, 1, shadow=0.25)
        c.restore()
    # bouncing chevrons pointing down to the product link
    ca = clamp(prog(t, t0 + 1.9, 0.3))
    for i in range(3):
        ph = ((t - t0) * 2.2 - i * 0.22) % 1.0
        y = 1510 + i * 34 + 10 * math.sin((t - t0) * 6)
        pth = skia.Path()
        pth.moveTo(CX - 34, y)
        pth.lineTo(CX, y + 26)
        pth.lineTo(CX + 34, y)
        c.drawPath(pth, paint(WHITE, ca * (0.35 + 0.65 * (1 - ph)), "stroke", 9))


def frame(t):
    surf = skia.Surface(W, H)
    c = surf.getCanvas()
    background(c, t)
    # steam is strongest in the hook and the vibe scene
    steam(c, t, 0.7 + 0.6 * window(t, 0, 3.4) + 0.6 * window(t, T_VIBE, T_CTA))
    bubbles(c, t, 0.35 + 0.5 * window(t, T_VIBE - 0.2, DUR, 0.5, 0.01) + 0.3 * window(t, 0, 3.3))
    if t < T_REVEAL + 0.5:
        s_hook(c, t)
    if T_REVEAL - 0.1 <= t < T_VIBE:
        s_reveal(c, t)
    if T_NOTES <= t < T_VIBE:
        s_notes(c, t)
    if T_VIBE - 0.1 <= t < T_CTA:
        s_vibe(c, t)
    if t >= T_CTA - 0.1:
        s_cta(c, t)
    for tm in (T_REVEAL, T_VIBE, T_CTA):
        steam_wipe(c, t, tm, 0.55)
    # fade in from white steam at the very start
    if t < 0.4:
        c.drawRect(skia.Rect.MakeWH(W, H), paint(PALE, 1 - eo(t / 0.4)))
    img = surf.makeImageSnapshot()
    return img.toarray(colorType=skia.kRGBA_8888_ColorType)[..., :3]


def render_chunk(args):
    i0, i1 = args
    return b"".join(np.ascontiguousarray(frame(i / FPS)).tobytes() for i in range(i0, i1))


def main():
    if len(sys.argv) >= 4 and sys.argv[1] == "--still":
        Image.fromarray(frame(float(sys.argv[2]))).save(sys.argv[3])
        return
    out = os.path.join(KAAF, "output", "_video_only.mp4")
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "fast",
                           "-crf", "14", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    step = 15
    chunks = [(i, min(NFRAMES, i + step)) for i in range(0, NFRAMES, step)]
    with Pool(os.cpu_count()) as pool:
        for n, data in enumerate(pool.imap(render_chunk, chunks)):
            ff.stdin.write(data)
            print(f"\rframes {min(NFRAMES, (n + 1) * step)}/{NFRAMES}", end="", flush=True)
    ff.stdin.close()
    ff.wait()
    print("\nsaved", out)


if __name__ == "__main__":
    main()
