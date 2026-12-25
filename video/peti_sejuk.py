#!/usr/bin/env python3
"""Render the Coway Multi Door 551L animation (1080x1920, 30 fps): on-screen text, no voiceover.

    python3 video/peti_sejuk.py                      # frames -> output/_video_only.mp4
    python3 video/peti_sejuk.py --still 8.0 a.png    # one frame, for checking
Drawing helpers come from render.py. The fridge is an illustration, not a product photo.
"""
import math
import multiprocessing

import numpy as np
import skia

import render as R
from render import (CX, H, INK, RED, TEAL, W, WHITE, YELLOW, P, button, clamp, col, eio, eo, mix, pop, prog, rays,
                    rrect, soft_circle, sparkle, text, tw)

DUR = 28.0
ICE = "#8FD3FF"
XF = 0.3
M0, ML = 6.2, 3.4            # first temperature range starts here; seconds per range
T_ONE = M0 + 4 * ML          # 19.8  "satu ruang"
T_END = 23.0

# Ranges as given on Coway Malaysia's 551L product page. Foods drawn for the last two are examples.
MODES = [
    dict(name="SEGAR", a=5, b=3, l1="BUAH & SAYUR", l2="5°C hingga 3°C", c="#5BE08A", bg=("#0E4A3A", "#04161A")),
    dict(name="MINUMAN", a=2, b=0, l1="AIR & MINUMAN", l2="2°C hingga 0°C", c="#19D3C5",
         bg=("#0B4A5C", "#04141C")),
    dict(name="CHILL", a=-1, b=-7, l1="SIMPAN SEKEJAP", l2="−1°C hingga −7°C", c="#59B4FF",
         bg=("#123E78", "#050F24")),
    dict(name="BEKU", a=-8, b=-20, l1="SIMPAN LAMA", l2="−8°C hingga −20°C", c="#B9A8FF",
         bg=("#2F2C80", "#080824")),
]
BASE_BG = ("#0F3F55", "#040F18")


# ------------------------------------------------------------------ background
def bg_at(t):
    keys = [(0, BASE_BG, TEAL)] + [(M0 + i * ML, m["bg"], m["c"]) for i, m in enumerate(MODES)] \
        + [(T_ONE, BASE_BG, TEAL)]
    cur = keys[0][1:]
    for t0, bg, g in keys[1:]:
        k = eio(prog(t, t0 - 0.1, 0.5))
        cur = ((mix(cur[0][0], bg[0], k), mix(cur[0][1], bg[1], k)), mix(cur[1], g, k))
    return cur


def cold(t):
    """0 = fridge, 1 = deep freeze; drives snow and frost."""
    return 0.15 + 0.85 * prog(t, M0 + 2 * ML, 2 * ML - 1) * (1 - prog(t, T_ONE, 0.5))


_r = np.random.default_rng(3)
SNOW = [(_r.uniform(0, W), _r.uniform(0, H), _r.uniform(3, 10), _r.uniform(60, 190), _r.uniform(0, 6.3), i / 90)
        for i in range(90)]


def background(c, t):
    (top, bot), glow = bg_at(t)
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    soft_circle(c, CX, 860, 820, glow, 0.32 + 0.04 * math.sin(t * 2))
    k = cold(t)
    for x, y, r, sp, ph, th in SNOW:
        a = clamp((k - th) * 6 + 0.2) * 0.6
        yy = (y + t * sp) % (H + 40) - 20
        c.drawCircle(x + 30 * math.sin(t + ph), yy, r, P(WHITE, a, blur=r * 0.3))


# ------------------------------------------------------------------ food (each stands on y=0, ~200 px tall)
def path(*pts):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q) if len(q) == 2 else p.cubicTo(*q)
    p.close()
    return p


def shine(c, x, y, h, a=0.45):
    c.drawLine(x, y, x, y + h, P(WHITE, a, stroke=9))


def apple(c):
    c.drawCircle(-24, -66, 64, P("#E8384A"))
    c.drawCircle(24, -66, 64, P("#E8384A"))
    c.drawCircle(38, -78, 40, P("#F4596A", 0.7, blur=10))
    c.drawLine(0, -122, 8, -156, P("#6B4226", stroke=9))
    c.drawPath(path((8, -140), (20, -178, 58, -176, 66, -160), (50, -132, 22, -132, 8, -140)), P("#58C46B"))
    c.drawCircle(-46, -92, 13, P(WHITE, 0.6))


def carrot(c):
    c.save()
    c.translate(0, -8)
    c.rotate(14)
    for a in (-24, 0, 24):
        c.save()
        c.translate(0, -150)
        c.rotate(a)
        c.drawOval(skia.Rect.MakeXYWH(-13, -72, 26, 80), P("#3FAE58"))
        c.restore()
    c.drawPath(path((-40, -140), (-44, -170, 44, -170, 40, -140), (32, -80, 14, -20, 0, 0),
                    (-14, -20, -32, -80, -40, -140)), P("#FF8A2B"))
    for y, w in ((-118, 24), (-88, 20), (-56, 14)):
        c.drawLine(-w, y, -w + 22, y + 3, P("#D96A12", stroke=6))
    c.restore()


def broccoli(c):
    rrect(c, -26, -90, 52, 90, 18, P("#9AD67A"))
    for x, y, r in ((-58, -112, 42), (58, -112, 42), (-26, -152, 48), (30, -152, 48), (0, -112, 48)):
        c.drawCircle(x, y, r, P("#2F9A4C"))
    for x, y, r in ((-64, -124, 16), (-30, -170, 18), (28, -168, 18), (52, -126, 15), (0, -124, 17)):
        c.drawCircle(x, y, r, P("#4FBE68"))


def bottle(c):
    rrect(c, -22, -232, 44, 26, 8, P("#1E78D6"))
    c.drawPath(path((-18, -206), (18, -206), (18, -180, 44, -176, 44, -144), (44, -14), (44, 0, 36, 0, 30, 0),
                    (-30, 0), (-36, 0, -44, 0, -44, -14), (-44, -144), (-44, -176, -18, -180, -18, -206)),
               P("#A9E2FF", 0.92))
    c.drawRect(skia.Rect.MakeXYWH(-44, -118, 88, 54), P("#1E78D6"))
    c.drawPath(path((0, -112), (10, -96, 14, -90, 14, -84), (14, -66, -14, -66, -14, -84),
                    (-14, -90, -10, -96, 0, -112)), P(WHITE))
    shine(c, -28, -152, 22, 0.8)


def juice(c):
    c.drawLine(18, -196, 34, -240, P(WHITE, stroke=10))
    c.drawPath(path((-52, -186), (52, -186), (40, 0), (-40, 0)), P(WHITE, 0.35))
    c.drawPath(path((-48, -152), (48, -152), (39, -4), (-39, -4)), P("#FFA62B"))
    c.drawCircle(46, -176, 32, P("#FF8A1F"))
    c.drawCircle(46, -176, 24, P("#FFD08A"))
    for a in range(3):
        dx, dy = 22 * math.cos(a * math.pi / 3), 22 * math.sin(a * math.pi / 3)
        c.drawLine(46 - dx, -176 - dy, 46 + dx, -176 + dy, P("#FF8A1F", stroke=4))
    shine(c, -26, -130, 80)


def milk(c):
    c.drawPath(path((-48, -160), (-26, -204), (26, -204), (48, -160)), P("#D8E6F0"))
    rrect(c, -30, -222, 60, 24, 5, P("#3E8EE8"))
    c.drawRect(skia.Rect.MakeXYWH(-48, -160, 96, 160), P(WHITE))
    c.drawRect(skia.Rect.MakeXYWH(-48, -60, 96, 60), P("#3E8EE8"))
    text(c, "SUSU", 0, -108, 34, "#1F5FB0", "black")


def fish(c, body="#7FB6D9"):
    rrect(c, -122, -26, 244, 26, 13, P("#F3F7FA"))
    c.drawPath(path((56, -76), (112, -122), (102, -76), (112, -32)), P("#5B93BA"))
    c.drawOval(skia.Rect.MakeXYWH(-104, -122, 180, 92), P(body))
    c.drawOval(skia.Rect.MakeXYWH(-90, -76, 146, 42), P("#D5EBF7", 0.8))
    c.drawCircle(-66, -86, 10, P(INK))
    c.drawCircle(-69, -89, 3.5, P(WHITE))
    for x in (-24, 4, 32):
        c.drawArc(skia.Rect.MakeXYWH(x - 14, -100, 26, 40), -80, 160, False, P("#5B93BA", stroke=5))


def meat(c):
    rrect(c, -112, -30, 224, 30, 12, P("#22303A"))
    c.drawPath(path((-92, -40), (-104, -108, -36, -130, 14, -118), (78, -116, 108, -76, 88, -36),
                    (30, -22, -60, -22, -92, -40)), P("#F6D5CF"))
    c.drawPath(path((-76, -48), (-84, -98, -32, -114, 12, -103), (64, -102, 88, -74, 74, -46),
                    (24, -34, -46, -34, -76, -48)), P("#D9434E"))
    c.drawCircle(38, -74, 15, P("#F6D5CF"))
    c.drawPath(skia.Path().moveTo(-52, -70).cubicTo(-30, -92, -12, -62, 8, -88), P("#F2A7A4", stroke=6))


def ice_cream(c):
    for x, y, cl in ((-34, -132, "#FF9EBB"), (34, -132, "#FFF0C9"), (0, -168, "#8A5A3C")):
        c.drawCircle(x, y, 42, P(cl))
        c.drawCircle(x - 13, y - 14, 8, P(WHITE, 0.5))
    c.drawPath(path((-92, -120), (92, -120), (72, 0), (-72, 0)), P("#FF6B8B"))
    rrect(c, -98, -130, 196, 26, 13, P(WHITE))
    text(c, "AISKRIM", 0, -56, 32, WHITE, "black")


def ice_cubes(c):
    for x, y, a in ((-50, 0, 0), (50, 0, 0), (2, -88, 9)):
        c.save()
        c.translate(x, y)
        c.rotate(a)
        rrect(c, -44, -88, 88, 88, 16, P("#BFE8FF", 0.95))
        rrect(c, -32, -76, 64, 64, 12, P(WHITE, 0.45))
        c.drawLine(-22, -64, -22, -42, P(WHITE, stroke=8))
        c.restore()


FOOD = [(broccoli, apple, carrot), (bottle, juice, milk), (fish, meat), (ice_cream, ice_cubes)]
FOOD_X = {3: (-262, 0, 262), 2: (-190, 190)}


# ------------------------------------------------------------------ fridge
FW, FH = 640, 960


def door(c, x, y, w, h, hinge_left, op):
    """One door; op 0..1 swings it open (foreshortened towards its hinge)."""
    sx = math.cos(op * math.radians(108))
    hingex = x if hinge_left else x + w
    c.save()
    c.translate(hingex, y)
    c.scale(sx, 1)
    x0 = 0 if hinge_left else -w
    if sx < 0:  # inner face with door bins
        rrect(c, x0, 0, w, h, 10, P("#DCE6EC"))
        for k in range(1, 4):
            rrect(c, x0 + 26, h * k / 4 - 12, w - 52, 48, 8, P("#A9C2CF"))
        c.restore()
        return
    p = P(WHITE)
    p.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(x0, 0), skia.Point(x0 + w, h)], [col("#4A555D"), col("#2A3238"), col("#3B454C"), col("#1D2328")],
        [0, 0.4, 0.6, 1]))
    rrect(c, x0 + 3, 3, w - 6, h - 6, 12, p)
    rrect(c, x0 + 3, 3, w - 6, h - 6, 12, P(WHITE, 0.13, stroke=3))
    hx = x0 + w - 24 if hinge_left else x0 + 12
    rrect(c, hx, h * 0.2, 12, h * 0.6, 6, P("#0C1114"))
    rrect(c, hx + 2, h * 0.2, 3, h * 0.6, 2, P("#8FA3AE", 0.7))
    c.restore()


def fridge(c, cx, cy, s, op=(0, 0, 0, 0), glow=TEAL, lit=0.0):
    """op/lit index: 0 top-left, 1 top-right, 2 bottom-left, 3 bottom-right."""
    if s <= 0:
        return
    split = 520
    c.save()
    c.translate(cx, cy)
    c.scale(s, s)
    c.translate(-FW / 2, -FH / 2)
    soft_circle(c, FW / 2, FH / 2, 760, glow, 0.45)
    c.drawOval(skia.Rect.MakeXYWH(-40, FH - 14, FW + 80, 64), P("#000000", 0.55, blur=22))
    for x in (40, FW - 90):
        rrect(c, x, FH - 8, 50, 26, 6, P("#0B0F12"))
    rrect(c, -10, -10, FW + 20, FH + 14, 22, P("#141A1E"))
    cells = [(0, 0, FW / 2, split), (FW / 2, 0, FW / 2, split),
             (0, split, FW / 2, FH - split), (FW / 2, split, FW / 2, FH - split)]
    for i, (x, y, w, h) in enumerate(cells):
        rrect(c, x + 6, y + 6, w - 12, h - 12, 10, P(mix("#7E929C", "#F4FBFF", min(1, op[i] * 2))))
        c.save()
        c.clipRect(skia.Rect.MakeXYWH(x + 6, y + 6, w - 12, h - 12))
        soft_circle(c, x + w / 2, y + 40, w * 0.8, WHITE, 0.9 * op[i])
        c.restore()
        n = 3 if i < 2 else 2
        for k in range(1, n + 1):
            yy = y + h * k / n - 14
            rrect(c, x + 12, yy, w - 24, 8, 4, P("#9FC3D4"))
            foods = FOOD[i]
            for j in range(2):
                f = foods[(k + j) % len(foods)]
                c.save()
                c.translate(x + w * (0.29 + 0.42 * j), yy)
                c.scale(0.5, 0.5)
                f(c)
                c.restore()
        if lit:
            rrect(c, x + 8, y + 8, w - 16, h - 16, 12, P(MODES[i]["c"], 0.45 * lit))
    for i, (x, y, w, h) in enumerate(cells):
        door(c, x, y, w, h, i % 2 == 0, op[i])
    c.restore()


# ------------------------------------------------------------------ scenes
def headline(c, s, y, size, colr, t, t0, maxw=960):
    size = min(size, size * maxw / tw(s, size))
    text(c, s, CX, y, size, colr, "anton", stroke=14, shadow=1, scale=pop(t, t0, 0.4))


def s_hook(c, t):  # 0 - 2.9
    rays(c, CX, 950, 18, 1300, t * 12, TEAL, 0.28)
    headline(c, "PETI SEJUK NI", 300, 150, WHITE, t + 0.35, 0.1)
    headline(c, "BOLEH TUKAR SUHU", 460, 150, YELLOW, t, 0.75)
    headline(c, "IKUT MAKANAN!", 620, 150, YELLOW, t, 1.15)
    wob = 6 * math.sin(t * 40) * math.exp(-abs(t - 2.3) * 4)
    fridge(c, CX + wob, 1150, 0.84 * (0.85 + 0.15 * eo(prog(t, 0, 0.6))))


def s_open(c, t):  # 2.9 - 6.2
    rays(c, CX, 950, 18, 1300, t * 12, TEAL, 0.28)
    headline(c, "4 PINTU", 330, 170, WHITE, t, 3.05)
    headline(c, "4 ZON SUHU", 510, 170, YELLOW, t, 4.15)
    op = [eio(prog(t, 3.2 + 0.17 * i, 0.75)) for i in range(4)]
    lit = eo(prog(t, 4.3, 0.4)) * (0.6 + 0.4 * math.sin((t - 4.3) * 5))
    fridge(c, CX, 1070, 0.8, op, lit=lit)
    text(c, "COWAY MULTI DOOR 551L", CX, 1525, 48, "#CFEAF2", "black", stroke=8, scale=pop(t, 4.7, 0.35))


def deg(v):
    return f"{'−' if round(v) < 0 else ''}{abs(round(v))}°C"


def bar(c, t, temp, colr):
    """Colour scale from 5 down to -20 with a moving marker."""
    x0, x1, y = 130, 950, 1505
    fx = lambda v: x0 + (5 - v) / 25 * (x1 - x0)
    p = P(WHITE, stroke=26)
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(x0, y), skia.Point(x1, y)],
                                               [col(m["c"]) for m in MODES], [0.05, 0.16, 0.36, 0.85]))
    c.drawLine(x0, y, x1, y, P(INK, 0.6, stroke=42))
    c.drawLine(x0, y, x1, y, p)
    x = fx(temp)
    c.drawCircle(x, y, 34, P("#000000", 0.4, blur=10))
    c.drawCircle(x, y, 32, P(WHITE))
    c.drawCircle(x, y, 19, P(colr))
    for v in (5, 0, -7, -20):
        text(c, deg(v)[:-1], fx(v), y + 66, 38, "#D6E8F0", "bold")


def s_modes(c, t):  # 6.2 - 19.8: one compartment whose temperature keeps dropping
    i = int(clamp((t - M0) // ML, 0, 3))
    m, t0 = MODES[i], M0 + i * ML
    lt = t - t0
    prev = MODES[i - 1]["b"] if i else 5
    temp = prev + (m["a"] - prev) * eio(prog(lt, 0, 0.35)) + (m["b"] - m["a"]) * eio(prog(lt, 0.75, 1.1))
    out = 1 - eo(prog(lt, ML - 0.25, 0.25)) if i < 3 else 1.0
    # progress dots
    for k in range(4):
        w = 90 if k == i else 44
        x = CX - 145 + sum((90 if q == i else 44) + 22 for q in range(k))
        rrect(c, x, 222, w, 14, 7, P(MODES[k]["c"] if k <= i else WHITE, 1 if k <= i else 0.3))
    text(c, m["name"], CX, 335, 150, m["c"], "anton", stroke=14, shadow=1, scale=pop(t, t0, 0.35), alpha=out)
    text(c, deg(temp), CX, 540, 235, WHITE, "anton", stroke=16, shadow=1, glow=m["c"],
         scale=1 + 0.08 * math.exp(-max(0, lt - 1.85) * 6) * (lt > 1.85))
    # compartment
    x, y, w, h = 110, 700, 860, 480
    entry = eo(prog(t, M0, 0.45))
    c.save()
    c.translate(CX, y + h / 2)
    c.scale(0.7 + 0.3 * entry, 0.7 + 0.3 * entry)
    c.translate(-CX, -y - h / 2)
    rrect(c, x - 26, y - 26, w + 52, h + 52, 46, P("#000000", 0.5, blur=26))
    rrect(c, x - 26, y - 26, w + 52, h + 52, 46, P("#232C32"))
    rrect(c, x - 26, y - 26, w + 52, h + 52, 46, P(m["c"], 0.9, stroke=6))
    c.save()
    c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), 28, 28), doAntiAlias=True)
    p = P(WHITE)
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, y), skia.Point(0, y + h)],
                                               [col("#FFFFFF"), col(mix("#DDEBF2", m["c"], 0.35))]))
    c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), p)
    for k in range(1, 8):  # metal back plate
        c.drawLine(x + w * k / 8, y, x + w * k / 8, y + h - 74, P("#9DB7C4", 0.25, stroke=3))
    rrect(c, CX - 170, y + 16, 340, 16, 8, P(WHITE))
    soft_circle(c, CX, y + 24, 420, WHITE, 0.9)
    base = y + h - 74
    c.drawRect(skia.Rect.MakeXYWH(x, base, w, 74), P("#B9D3DF"))
    c.drawRect(skia.Rect.MakeXYWH(x, base, w, 10), P(WHITE, 0.9))
    foods = FOOD[i]
    for k, f in enumerate(foods):
        a = 0.3 + 0.16 * k
        q = prog(lt, a, 0.32)
        if q <= 0:
            continue
        fall = (1 - q * q) * -520
        sq = 0.16 * math.exp(-(lt - a - 0.32) * 9) * math.cos((lt - a - 0.32) * 26) if q >= 1 else -0.06
        fx = CX + FOOD_X[len(foods)][k] - 1000 * (1 - out)
        c.drawOval(skia.Rect.MakeXYWH(fx - 85, base - 4, 170, 24), P("#40606E", 0.35 * q, blur=7))
        c.save()
        c.translate(fx, base + 10 + fall)
        c.scale(1.38 * (1 + sq), 1.38 * (1 - sq))
        f(c)
        if i == 3:  # rime builds up while the temperature falls
            z = eo(prog(lt, 1.1, 1.0))
            rng = np.random.default_rng(k)
            for _ in range(14):
                sparkle(c, rng.uniform(-80, 80), rng.uniform(-180, -10), rng.uniform(5, 13), WHITE, 0.9 * z)
        c.restore()
    # cold air
    k = cold(t)
    for j in range(7):
        ph = (t * 0.35 + j / 7) % 1
        soft_circle(c, x + w * ((j * 0.37) % 1), y + ph * h, 120 + 60 * ph, WHITE,
                    (0.15 + 0.5 * k) * math.sin(math.pi * ph))
    # frost creeping in from the corners, with icicles
    fr = clamp((k - 0.35) / 0.65)
    if fr > 0:
        for ax, ay in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)):
            soft_circle(c, ax, ay, 260 * fr, WHITE, 0.95)
        for j in range(17):
            ix = x + (j + 0.5) * w / 17
            ln = (26 + 46 * abs(math.sin(j * 2.3))) * fr
            c.drawPath(path((ix - 21, y), (ix + 21, y), (ix, y + ln)), P("#D8F1FF", 0.95))
    c.restore()
    c.restore()
    text(c, m["l1"], CX, 1300, 96, YELLOW, "anton", stroke=12, shadow=1, scale=pop(t, t0 + 0.55, 0.35), alpha=out)
    text(c, m["l2"], CX, 1394, 50, WHITE, "black", stroke=9, alpha=out * eo(prog(t, t0 + 0.8, 0.3)))
    bar(c, t, temp, m["c"])


def s_one(c, t):  # 19.8 - 23: fridge <-> freezer switch
    headline(c, "SATU RUANG", 310, 160, WHITE, t, T_ONE + 0.1)
    headline(c, "BOLEH TUKAR FUNGSI", 470, 130, YELLOW, t, T_ONE + 0.45)
    k = eio(prog(t, T_ONE + 1.2, 0.35)) - eio(prog(t, T_ONE + 2.2, 0.35))
    colr = mix("#5BE08A", "#8E9BFF", k)
    s = pop(t, T_ONE + 0.3, 0.45)
    c.save()
    c.translate(CX, 900)
    c.scale(s, s)
    soft_circle(c, 0, 0, 560, colr, 0.5)
    rrect(c, -330, -150, 660, 300, 150, P("#000000", 0.45, blur=24))
    rrect(c, -330, -150, 660, 300, 150, P(colr))
    rrect(c, -330, -150, 660, 300, 150, P(WHITE, 0.5, stroke=6))
    kx = -180 + 360 * k
    c.drawCircle(kx, 8, 124, P("#000000", 0.35, blur=12))
    c.drawCircle(kx, 0, 122, P(WHITE))
    if k < 0.5:
        c.save()
        c.translate(kx, 68)
        c.scale(0.82, 0.82)
        apple(c)
        c.restore()
    else:
        for a in range(6):  # snowflake
            c.save()
            c.translate(kx, 0)
            c.rotate(a * 60 + t * 40)
            c.drawLine(0, 0, 0, -78, P("#5B6BE8", stroke=11))
            c.drawLine(0, -46, -20, -66, P("#5B6BE8", stroke=9))
            c.drawLine(0, -46, 20, -66, P("#5B6BE8", stroke=9))
            c.restore()
    c.restore()
    for lab, x, a in (("PETI SEJUK", 300, 1 - k), ("SEJUK BEKU", 780, k)):
        text(c, lab, x, 1145, 76, mix("#7F98A3", WHITE, a), "anton", stroke=10, scale=s * (0.92 + 0.12 * a))
    text(c, "ikut keperluan keluarga anda", CX, 1290, 50, "#DDF3F0", "black", stroke=8,
         alpha=eo(prog(t, T_ONE + 0.9, 0.35)))


def s_end(c, t):  # 23 - 28
    rays(c, CX, 720, 20, 1200, t * 16, TEAL, 0.35)
    op = [0.0] * 4
    text(c, "NAK TAHU HARGA?", CX, 270, 128, YELLOW, "anton", stroke=14, shadow=1, scale=pop(t, T_END + 0.15, 0.4))
    fridge(c, CX, 700, 0.66 * pop(t, T_END + 0.05, 0.45), op)
    for j in range(8):
        a = max(0, math.sin(t * 2.6 + j * 1.7))
        sparkle(c, CX + 400 * math.cos(j * 0.8 + 0.3), 700 + 330 * math.sin(j * 0.8 + 0.3), 30, WHITE, a * 0.9, 45 * a)
    button(c, CX, 1130, 720, 126, "DM SAYA", YELLOW, INK, "chat", pop(t, T_END + 0.6, 0.4), T_END + 1.3, t)
    button(c, CX, 1282, 720, 126, "LINK DI BIO", WHITE, INK, "link", pop(t, T_END + 0.85, 0.4), T_END + 2.1, t)
    text(c, "ALIFF SHAFIQ", CX, 1428, 104, WHITE, "anton", stroke=12, shadow=1, glow=TEAL,
         scale=pop(t, T_END + 1.1, 0.4))
    text(c, "Ilustrasi sahaja. Rujuk Coway untuk spesifikasi penuh.", CX, 1530, 30, "#B9D2DB", "bold",
         alpha=eo(prog(t, T_END + 1.4, 0.4)))


SCENES = [(0, 2.9, s_hook), (2.9, M0, s_open), (M0, T_ONE, s_modes), (T_ONE, T_END, s_one), (T_END, DUR + 1, s_end)]
R.FLASHES = [2.9, M0]


def draw_frame(c, frame):
    t = frame / R.FPS
    background(c, t)
    for t0, t1, fn in SCENES:
        if not t0 <= t < t1 + XF:
            continue
        # fully fade the old scene before the new text lands, so headlines never overlap
        a = (eo(prog(t, t0, XF)) if t0 else 1.0) * (1 - eo(prog(t, t1, XF * 0.6)))
        if a <= 0.004:
            continue
        if a < 0.999:
            c.saveLayerAlpha(None, int(a * 255))
        fn(c, min(t, t1 - 0.001) if fn is s_modes else t)
        if a < 0.999:
            c.restore()
    R.draw_overlay(c, t, frame)


if __name__ == "__main__":
    multiprocessing.set_start_method("fork")  # workers must inherit the overrides below
    R.draw_frame, R.DUR, R.NFRAMES = draw_frame, DUR, int(DUR * R.FPS)
    R.main()
