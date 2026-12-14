#!/usr/bin/env python3
"""Render the Coway washer dryer "kira duit dobi" video (1080x1920, 30 fps), synced to
assets/washer-dryer-voiceover.mp3. Drawing helpers come from render.py (the massage-chair video).

    python3 video/washer.py                      # full render -> output/_wd_video_only.mp4
    python3 video/washer.py --still 13.8 a.png   # one frame, for checking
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

import render as R
from render import (CX, FPS, GOLD, H, INK, PINK, RED, TEAL, W, WHITE, YELLOW, P, clamp, col, decay, eio, eo,
                    eob, hx, mix, pop, prog, rrect, rays, soft_circle, sparkle, text, tw)

HERE = R.HERE
REPO = R.REPO
VOICE = os.path.join(REPO, "assets", "washer-dryer-voiceover.mp3")
DUR = 37.5
NFRAMES = int(round(DUR * FPS))
BLUE, SKY, GREEN = "#3FA9FF", "#9FD8FF", "#3DDC84"


# ------------------------------------------------------------------ voice loudness
def load_env():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", VOICE, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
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
WORDS = json.load(open(os.path.join(HERE, "washer_captions.json")))
CHUNKS = R.build_chunks(WORDS)
CAPTION_END = 33.15  # the CTA buttons carry the last words
CAP_Y = 1440


def draw_captions(c, t):
    if t >= CAPTION_END:
        return
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        size, gap = 74, 24
        f = R.font("black", size)
        widths = [f.measureText(R.clean(w["w"])) for w in ch]
        act = [w["s"] - 0.03 <= t < w["e"] + 0.02 for w in ch]
        scs = [1.0 + 0.14 * eob(prog(t, w["s"] - 0.03, 0.18)) if a else 1.0 for w, a in zip(ch, act)]
        total = sum(wd * sc for wd, sc in zip(widths, scs)) + gap * (len(ch) - 1)
        k = min(1.0, 940 / total)
        a_in, a_out = eo(prog(t, s, 0.12)), 1 - prog(t, e - 0.1, 0.1)
        y = CAP_Y + (1 - a_in) * 30
        bk = k * (0.9 + 0.1 * eob(prog(t, s, 0.25)))
        c.save()
        c.translate(CX, y)
        c.scale(bk, bk)
        c.translate(-CX, -y)
        x = CX - total / 2
        for w, wd, sc, active in zip(ch, widths, scs, act):
            spoken = t >= w["s"] - 0.03
            colr = YELLOW if active else (WHITE if spoken else "#BFD3DA")
            text(c, R.clean(w["w"]), x + wd * sc / 2, y, size, colr, "black", stroke=13, shadow=1,
                 alpha=a_in * a_out * (1 if spoken else 0.75), scale=sc)
            x += wd * sc + gap
        c.restore()


# ------------------------------------------------------------------ props
def washer(c, x, y, s, t, spin=1.0, body="#F4F7FA", trim="#D5DEE6", coin_slot=False, alpha=1.0, clothes=True):
    """Front-loading washer dryer, centred on (x, y); about 560*s wide, 700*s tall."""
    if s <= 0.002 or alpha <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    if alpha < 0.999:
        c.saveLayerAlpha(None, int(alpha * 255))
    c.drawOval(skia.Rect.MakeXYWH(-270, 330, 540, 50), P("#000000", 0.45, blur=20))
    pb = skia.Paint(AntiAlias=True)
    pb.setShader(skia.GradientShader.MakeLinear([skia.Point(-280, 0), skia.Point(280, 0)],
                                                [col(body), col(mix(body, "#FFFFFF", 0.6)), col(mix(body, "#7A8A99", 0.25))],
                                                [0, 0.35, 1]))
    rrect(c, -280, -350, 560, 700, 46, pb)
    rrect(c, -280, -350, 560, 700, 46, P(trim, stroke=6))
    # control panel
    c.drawLine(-260, -205, 260, -205, P(trim, stroke=5))
    if coin_slot:
        rrect(c, -230, -310, 150, 70, 14, P("#2B3640"))
        text(c, "RM", -155, -275, 40, YELLOW, "black")
        rrect(c, 110, -320, 26, 90, 8, P("#2B3640"))
        c.drawCircle(195, -275, 34, P(trim))
    else:
        rrect(c, -235, -305, 230, 66, 14, P("#0E2230"))
        mins = int(48 - (t * 3) % 48)
        text(c, f"0:{mins:02d}", -120, -272, 46, "#5CE1FF", "black", glow="#2BB8FF")
        for i in range(3):
            c.drawCircle(50 + i * 52, -272, 15, P(["#3DDC84", "#3FA9FF", "#FFB547"][i]))
        c.drawCircle(215, -272, 44, P(trim))
        c.drawCircle(215, -272, 34, P(WHITE))
        a = t * 0.6
        c.drawLine(215, -272, 215 + math.cos(a) * 26, -272 + math.sin(a) * 26, P("#7A8A99", stroke=8))
    # door
    dy = 60
    c.drawCircle(0, dy, 215, P(trim))
    c.drawCircle(0, dy, 200, P("#C3CDD6"))
    c.drawCircle(0, dy, 168, P("#16364A"))
    c.save()
    c.clipPath(skia.Path().addCircle(0, dy, 166))
    rot = t * 300 * spin
    if clothes:
        cols = ["#FF6B8B", YELLOW, "#3DDC84", "#FFFFFF", "#7FA7FF", "#FF9F43"]
        for i in range(9):
            a = math.radians(rot + i * 40)
            r = 70 + 40 * ((i * 37) % 3) / 2
            cx, cy = math.cos(a) * r, dy + math.sin(a) * r * 0.9 + 30
            c.save()
            c.translate(cx, cy)
            c.rotate(rot * 0.8 + i * 60)
            rrect(c, -46, -26, 92, 52, 24, P(cols[i % len(cols)], 0.95))
            c.restore()
    # glass glare
    gp = skia.Paint(AntiAlias=True)
    gp.setShader(skia.GradientShader.MakeLinear([skia.Point(-160, dy - 160), skia.Point(120, dy + 140)],
                                                [col("#FFFFFF", 0.35), col("#FFFFFF", 0.0)]))
    c.drawCircle(0, dy, 168, gp)
    c.restore()
    c.drawCircle(0, dy, 168, P("#9AA9B6", stroke=8))
    rrect(c, 182, dy - 40, 30, 80, 12, P("#AEB9C3"))
    rrect(c, -250, 300, 500, 26, 13, P(trim))
    if alpha < 0.999:
        c.restore()
    c.restore()


def calculator(c, x, y, s, disp, disp_col=INK, presses=(), t=0.0, flash=0.0):
    """Calculator centred on (x, y), 560*s x 780*s. presses: [(time, key)] to animate."""
    if s <= 0.002:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rrect(c, -280, -370, 560, 780, 54, P("#000000", 0.45, blur=24))
    rrect(c, -280, -390, 560, 780, 54, P("#25303B"))
    rrect(c, -280, -390, 560, 780, 54, P("#3C4B58", stroke=6))
    rrect(c, -235, -345, 470, 170, 24, P(mix("#C9E7B9", "#FFFFFF", flash)))
    rrect(c, -235, -345, 470, 170, 24, P("#8DAF7E", stroke=5))
    size = 118
    while tw(disp, size, "anton") > 420 and size > 40:
        size -= 4
    text(c, disp, 215, -258, size, disp_col, "anton", align="r")
    keys = ["C", "÷", "×", "-", "7", "8", "9", "+", "4", "5", "6", "=", "1", "2", "3", "0"]
    for i, k in enumerate(keys):
        r_, c_ = divmod(i, 4)
        kx, ky = -175 + c_ * 117, -90 + r_ * 112
        pressed = 0.0
        for pt, pk in presses:
            if pk == k and t >= pt:
                pressed = max(pressed, 1 - prog(t, pt, 0.22))
        kc = YELLOW if k == "=" else ("#FF8A3D" if k in "÷×-+" else ("#E05A5A" if k == "C" else "#4A5B6A"))
        sc = 1 - 0.12 * pressed
        c.save()
        c.translate(kx, ky)
        c.scale(sc, sc)
        rrect(c, -50, -42, 100, 92, 22, P("#141B22"))
        rrect(c, -50, -48, 100, 90, 22, P(mix(kc, "#FFFFFF", 0.35 * pressed)))
        text(c, k, 0, -4, 52, INK if k == "=" else WHITE, "black")
        c.restore()
    c.restore()


def price_tag(c, x, y, s, label, rot, colr=YELLOW):
    if s <= 0.002:
        return
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    c.drawLine(0, -170, 0, -70, P("#E8E8E8", stroke=6))
    p = skia.Path().moveTo(-150, -40).lineTo(0, -100).lineTo(150, -40).lineTo(150, 120).lineTo(-150, 120).close()
    c.drawPath(p, P("#000000", 0.45, blur=16))
    c.drawPath(p, P(colr))
    c.drawCircle(0, -55, 14, P("#1B2134"))
    text(c, label, 0, 45, 120, INK, "anton")
    c.restore()


def starburst(c, x, y, r, n, colr, rot=0):
    p = skia.Path()
    for i in range(n * 2):
        a = math.radians(rot + i * 180 / n)
        rr = r if i % 2 == 0 else r * 0.84
        px, py = x + math.cos(a) * rr, y + math.sin(a) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    c.drawPath(p, P(colr))


def car(c, x, y, s, colr="#FF6B6B", wheel_rot=0.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.drawOval(skia.Rect.MakeXYWH(-190, 70, 380, 30), P("#000000", 0.4, blur=10))
    cab = skia.Path().moveTo(-110, -30).lineTo(-60, -110).lineTo(70, -110).lineTo(120, -30).close()
    c.drawPath(cab, P(mix(colr, "#000000", 0.15)))
    c.drawPath(skia.Path().moveTo(-85, -38).lineTo(-50, -95).lineTo(0, -95).lineTo(0, -38).close(), P(SKY))
    c.drawPath(skia.Path().moveTo(15, -38).lineTo(15, -95).lineTo(62, -95).lineTo(95, -38).close(), P(SKY))
    rrect(c, -190, -40, 380, 100, 34, P(colr))
    c.drawCircle(170, -5, 12, P(YELLOW))
    for wx in (-105, 105):
        c.drawCircle(wx, 60, 44, P("#1B2134"))
        c.drawCircle(wx, 60, 20, P("#C3CDD6"))
        for k in range(3):
            a = wheel_rot + k * 2.094
            c.drawLine(wx, 60, wx + math.cos(a) * 18, 60 + math.sin(a) * 18, P("#1B2134", stroke=5))
    c.restore()


def fuel_gauge(c, x, y, r, level):
    c.drawCircle(x, y, r, P("#0E1A26"))
    c.drawCircle(x, y, r, P(WHITE, 0.8, stroke=6))
    arc = skia.Path().addArc(skia.Rect.MakeXYWH(x - r * 0.78, y - r * 0.78, r * 1.56, r * 1.56), 200, 140)
    c.drawPath(arc, P("#3C4B58", stroke=r * 0.12, cap=False))
    red = skia.Path().addArc(skia.Rect.MakeXYWH(x - r * 0.78, y - r * 0.78, r * 1.56, r * 1.56), 200, 30)
    c.drawPath(red, P(RED, stroke=r * 0.12, cap=False))
    text(c, "E", x - r * 0.62, y + r * 0.05, r * 0.3, RED, "black")
    text(c, "F", x + r * 0.62, y + r * 0.05, r * 0.3, WHITE, "black")
    a = math.radians(200 + 140 * level)
    c.drawLine(x, y, x + math.cos(a) * r * 0.7, y + math.sin(a) * r * 0.7, P(YELLOW, stroke=r * 0.07))
    c.drawCircle(x, y, r * 0.09, P(YELLOW))
    text(c, "MINYAK", x, y + r * 0.45, r * 0.22, "#BFD3DA", "black")


def kid(c, x, y, s, colr, alpha=1.0):
    R.icon_person(c, x, y, s, colr, alpha)


def house(c, x, y, w, h, f, colr=WHITE):
    """Outline of a house drawn progressively (f 0..1); (x, y) is the floor centre."""
    p = skia.Path()
    p.moveTo(x - w / 2, y - h * 0.62)
    p.lineTo(x - w / 2, y)
    p.lineTo(x + w / 2, y)
    p.lineTo(x + w / 2, y - h * 0.62)
    p.moveTo(x - w / 2 - 50, y - h * 0.58)
    p.lineTo(x, y - h)
    p.lineTo(x + w / 2 + 50, y - h * 0.58)
    c.drawPath(R.partial(p, f), P(colr, stroke=20))


def sun_moon(c, x, y, r, f, t):
    """f 0 -> sun, 1 -> moon."""
    if f < 1:
        a = 1 - f
        for i in range(10):
            ang = math.radians(i * 36 + t * 30)
            c.drawLine(x + math.cos(ang) * r * 1.25, y + math.sin(ang) * r * 1.25, x + math.cos(ang) * r * 1.6,
                       y + math.sin(ang) * r * 1.6, P(YELLOW, a, stroke=r * 0.14))
        c.drawCircle(x, y, r, P(YELLOW, a))
    if f > 0:
        c.save()
        c.saveLayerAlpha(None, int(255 * f))
        c.drawCircle(x, y, r, P("#E8EEFF"))
        p = skia.Paint(AntiAlias=True, Color=col("#000000"))
        p.setBlendMode(skia.BlendMode.kClear)
        c.drawCircle(x + r * 0.45, y - r * 0.3, r * 0.85, p)
        c.restore()
        c.restore()
        for i, (dx, dy) in enumerate(((-1.4, -0.9), (1.5, 0.8), (-1.0, 1.2))):
            sparkle(c, x + dx * r, y + dy * r, r * 0.22, WHITE, f * (0.6 + 0.4 * math.sin(t * 4 + i)))


def cross(c, x, y, r, f):
    p = skia.Path().moveTo(x - r, y - r).lineTo(x + r, y + r).moveTo(x + r, y - r).lineTo(x - r, y + r)
    c.drawPath(R.partial(p, f), P(RED, stroke=r * 0.28))


def check(c, x, y, s, f, colr=GREEN):
    c.drawPath(R.partial(R.check_path(x, y, s), f), P(colr, stroke=s * 0.24))


# ------------------------------------------------------------------ background (soap bubbles)
PALETTE = [  # time, top, bottom, glow
    (0.0, "#0A2F55", "#020A16", BLUE),
    (4.0, "#1C2440", "#060912", "#7FA7FF"),
    (7.85, "#2A1F45", "#08060F", "#B28CFF"),
    (13.2, "#4A0F1C", "#12040A", RED),
    (15.1, "#22183C", "#07050E", "#9B7BFF"),
    (20.0, "#05505A", "#01161C", TEAL),
    (29.85, "#0B2A4F", "#020A16", BLUE),
    (32.1, "#05505A", "#01161C", TEAL),
]


def palette(t):
    cur = [hx(x) for x in PALETTE[0][1:]]
    for k in PALETTE[1:]:
        if t >= k[0]:
            f = eio(prog(t, k[0], 0.6))
            cur = [mix(cur[i], k[1 + i], f) for i in range(3)]
    return cur


_rng = np.random.default_rng(11)
BUBBLES = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(10, 46), _rng.uniform(40, 120),
            _rng.uniform(0, 6.28)) for _ in range(30)]


def draw_bg(c, t):
    top, bot, glow = palette(t)
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    e = env(t)
    soft_circle(c, CX, 820, 760 + 140 * e, glow, 0.22 + 0.26 * e)
    for x, y, r, sp, ph in BUBBLES:
        yy = (y - t * sp) % (H + 120) - 60
        xx = x + math.sin(t * 0.8 + ph) * 26
        rr = r * (1 + 0.25 * e)
        c.drawCircle(xx, yy, rr, P(WHITE, 0.05 + 0.04 * e))
        c.drawCircle(xx, yy, rr, P(WHITE, 0.22 + 0.15 * e, stroke=2.5))
        c.drawCircle(xx - rr * 0.35, yy - rr * 0.35, rr * 0.2, P(WHITE, 0.4))


FLASHES = [13.2, 20.84, 23.2]
IMPACTS = [(0.0, 14), (6.6, 14), (9.78, 14), (13.2, 30), (20.84, 22), (23.2, 26), (31.34, 12), (33.22, 10),
           (34.56, 10)]


def draw_overlay(c, t, frame):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.45), H * 0.72,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.55)],
                                               [0, 0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    g = skia.Paint()
    g.setAlphaf(0.06)
    g.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(R.GRAIN[frame % len(R.GRAIN)], skia.Rect.MakeWH(W, H), skia.SamplingOptions(), g)
    for tf in FLASHES:
        a = 0.5 * decay(t, tf, 14) if t >= tf else 0
        if a > 0.01:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, a))
    # fade to black at the very end
    k = prog(t, DUR - 0.6, 0.6)
    if k > 0:
        c.drawRect(skia.Rect.MakeWH(W, H), P("#000000", k))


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
def s_hook(c, t):  # 0 - 4.0  "Sebulan korang habis berapa kat dobi? Jom kira sama-sama."
    rays(c, CX, 950, 18, 1300, t * 22, BLUE, 0.2 * eo(prog(t, 0, 0.3)))
    text(c, "SEBULAN HABIS", CX, 250, 96, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 0.0, 0.35))
    text(c, "BERAPA", CX, 395, 190, YELLOW, "anton", stroke=16, shadow=1, scale=pop(t, 1.16, 0.4), glow=GOLD,
         rot=math.sin(t * 6) * 2 * (t > 1.16))
    text(c, "KAT DOBI?", CX, 545, 110, SKY, "anton", stroke=12, shadow=1, scale=pop(t, 1.7, 0.35))
    # the calculator bounces in; '???' until "Jom kira"
    s = pop(t, 0.15, 0.5) * 0.92
    bob = math.sin(t * 3) * 8
    disp = "???" if t < 2.46 else ("0" if t < 3.06 else "12")
    presses = [(2.6, "C"), (3.06, "1"), (3.3, "2")]
    calculator(c, CX, 1020 + bob, s, disp, INK if t >= 2.46 else "#4F6B45", presses, t,
               flash=decay(t, 2.46, 6) if t >= 2.46 else 0)
    if t >= 2.46:
        c.save()
        c.translate(905, 655)
        c.rotate(12)
        sc = pop(t, 2.46, 0.35) * 0.85
        c.scale(sc, sc)
        starburst(c, 0, 0, 120, 14, RED, t * 20)
        text(c, "JOM", 0, -26, 58, WHITE, "anton")
        text(c, "KIRA!", 0, 32, 58, WHITE, "anton")
        c.restore()


def s_dobi(c, t):  # 4.0 - 7.85  "Basuh dengan kering, sekali pergi lebih kurang RM12."
    # neon DOBI sign
    on = 1.0 if t > 4.35 else (0.3 if int(t * 20) % 2 else 1.0)
    sa = eo(prog(t, 4.0, 0.3))
    rrect(c, CX - 260, 200, 520, 150, 30, P("#0B1420", 0.85 * sa))
    rrect(c, CX - 260, 200, 520, 150, 30, P("#FF5FA2", 0.9 * sa * on, stroke=8))
    text(c, "DOBI", CX, 277, 120, "#FFD1E6", "anton", alpha=sa * on, glow="#FF5FA2")
    # two machines: washer then dryer
    for i, (lab, t0, xx) in enumerate((("BASUH", 4.08, CX - 250), ("KERING", 4.42, CX + 250))):
        s = pop(t, t0, 0.45) * 0.72
        washer(c, xx, 820, s, t, spin=1.4, body="#C9D3DA", trim="#9AA9B6", coin_slot=True)
    # coin + price tag
    if t >= 5.2:
        text(c, "1 KALI PERGI", CX, 440, 76, WHITE, "anton", stroke=10, shadow=1, scale=pop(t, 5.2, 0.35))
    if t >= 6.6:
        k = t - 6.6
        sw = 16 * math.exp(-k * 3) * math.sin(k * 11)
        price_tag(c, CX, 1250, pop(t, 6.6, 0.4) * 1.05, "RM12", sw)
        for i in range(6):
            ang = -math.pi / 2 + (i - 2.5) * 0.45
            d = eo(prog(t, 6.62, 0.6)) * 330
            a = 1 - prog(t, 6.9, 0.5)
            if a > 0:
                R.coin(c, CX + math.cos(ang) * d, 1250 + math.sin(ang) * d, 40, rot=t * 9 + i, alpha=a)
    for lab, t0, xx in (("BASUH", 4.08, CX - 250), ("KERING", 4.42, CX + 250)):
        text(c, lab, xx, 1115, 70, WHITE, "anton", stroke=10, shadow=1, scale=pop(t, t0 + 0.05, 0.35))


DAYS = ["ISN", "SEL", "RAB", "KHA", "JUM", "SAB", "AHD"]
WASH_DAYS = (0, 2, 5)


def s_anak(c, t):  # 7.85 - 11.0  "Anak ramai, seminggu kena pergi 3 kali."
    text(c, "ANAK RAMAI", CX, 270, 150, YELLOW, "anton", stroke=14, shadow=1, scale=pop(t, 7.92, 0.4), glow=GOLD)
    # pile of laundry growing in the middle
    grow = eo(prog(t, 8.0, 1.2))
    cols = ["#FF6B8B", "#3FA9FF", YELLOW, "#3DDC84", "#FF9F43", WHITE, "#B28CFF"]
    rng = np.random.default_rng(5)
    for i in range(22):
        if i / 22 > grow:
            break
        row = i // 5
        x = CX + rng.uniform(-200, 200) * (1 - row * 0.15)
        y = 870 - row * 55 + rng.uniform(-12, 12)
        c.save()
        c.translate(x, y)
        c.rotate(rng.uniform(-25, 25))
        rrect(c, -80, -32, 160, 64, 30, P(cols[i % len(cols)]))
        c.restore()
    # five kids around the pile
    pos = [(CX - 380, 930), (CX - 230, 700), (CX, 600), (CX + 230, 700), (CX + 380, 930)]
    kcols = ["#FF6B8B", SKY, YELLOW, "#3DDC84", "#FF9F43"]
    for i, (x, y) in enumerate(pos):
        s = pop(t, 8.08 + i * 0.12, 0.35) * 1.5
        if s > 0:
            kid(c, x, y + math.sin(t * 6 + i) * 6, s, kcols[i])
    # the week
    if t >= 8.88:
        a = eo(prog(t, 8.88, 0.3))
        text(c, "SEMINGGU", CX, 1065, 62, WHITE, "black", alpha=a)
        for i, d in enumerate(DAYS):
            x = CX + (i - 3) * 138
            s = pop(t, 8.9 + i * 0.05, 0.3)
            on = i in WASH_DAYS and t >= 9.78 + WASH_DAYS.index(i) * 0.12
            c.save()
            c.translate(x, 1175)
            c.scale(s, s)
            rrect(c, -60, -60, 120, 120, 26, P(YELLOW if on else "#1B2134", 1))
            rrect(c, -60, -60, 120, 120, 26, P(YELLOW if on else "#5A6B7A", stroke=5))
            text(c, d, 0, 0, 40, INK if on else WHITE, "black")
            c.restore()
    if t >= 9.78:
        c.save()
        c.translate(CX, 1320)
        c.rotate(-4)
        s = pop(t, 9.78, 0.4) * 0.8
        c.scale(s, s)
        rrect(c, -230, -70, 460, 140, 30, P(RED))
        text(c, "× 3 KALI", 0, 0, 110, WHITE, "anton")
        c.restore()


def s_kira(c, t):  # 11.0 - 15.1  "Sebulan, 4 minggu, RM144."
    text(c, "SEBULAN", CX, 270, 140, WHITE, "anton", stroke=14, shadow=1, scale=pop(t, 11.04, 0.4))
    if t < 11.72:
        disp = "12 × 3"
    elif t < 12.4:
        disp = "12 × 3 × 4"
    elif t < 13.2:
        disp = "12 × 3 × 4 ="
    else:
        n = int(round(144 * eo(prog(t, 13.2, 0.55))))
        disp = f"RM{n}"
    presses = [(11.1, "×"), (11.3, "3"), (11.72, "×"), (11.95, "4"), (12.9, "=")]
    shake = 14 * decay(t, 13.2, 5) * math.sin(t * 60) if t >= 13.2 else 0
    big = t >= 13.2
    if not big:
        text(c, "× 4 MINGGU", CX, 420, 90, SKY, "anton", stroke=10, shadow=1, scale=pop(t, 11.72, 0.35))
    else:
        c.save()
        c.translate(CX, 430)
        c.rotate(-3)
        s = pop(t, 13.2, 0.4)
        c.scale(s, s)
        rrect(c, -380, -78, 760, 156, 34, P(RED))
        text(c, "= RM144 SEBULAN", 0, 0, 100, WHITE, "anton")
        c.restore()
        # coins burst out of the calculator
        rng = np.random.default_rng(9)
        dt = t - 13.2
        for i in range(26):
            vx, vy = rng.uniform(-800, 800), rng.uniform(-1700, -700)
            x, y = CX + vx * dt, 760 + vy * dt + 1900 * dt * dt
            if y < H + 60:
                R.coin(c, x, y, rng.uniform(28, 46), rot=t * rng.uniform(6, 12))
    calculator(c, CX + shake, 940, 0.95 + 0.05 * pop(t, 13.2, 0.4) * big, disp,
               RED if big else INK, presses, t, flash=decay(t, 13.2, 4) if big else 0)


def s_lagi(c, t):  # 15.1 - 20.0  "Tu belum kira minyak kereta dan sejam setengah duduk tunggu kat dobi setiap kali."
    text(c, "TU BELUM KIRA...", CX, 260, 104, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 15.18, 0.4))
    # car + fuel gauge (left)
    lx = CX - 245
    if t >= 15.6:
        k = eo(prog(t, 15.6, 0.5))
        car(c, lx - 300 * (1 - k), 760, 0.95, wheel_rot=t * 8 * (1 - k * 0.8))
        lvl = 1 - 0.85 * eo(prog(t, 15.9, 1.4))
        fuel_gauge(c, lx, 1015, 120 * pop(t, 15.8, 0.4), lvl)
        text(c, "+ MINYAK", lx, 1200, 84, YELLOW, "anton", stroke=10, shadow=1, scale=pop(t, 15.76, 0.35))
    # clock (right)
    rx = CX + 245
    if t >= 17.04:
        s = pop(t, 17.04, 0.4)
        spin = 1.5 * eo(prog(t, 17.04, 2.2))
        R.clock(c, rx, 860, 170 * s, t, spin)
        text(c, "+ 1.5 JAM", rx, 1080, 84, YELLOW, "anton", stroke=10, shadow=1, scale=pop(t, 17.2, 0.35))
        text(c, "TUNGGU KAT DOBI", rx, 1165, 44, WHITE, "black", scale=pop(t, 18.16, 0.3))
    # total time, the hidden cost
    if t >= 18.86:
        c.save()
        c.translate(CX, 470)
        c.rotate(-3)
        s = pop(t, 18.86, 0.4)
        c.scale(s, s)
        rrect(c, -380, -75, 760, 150, 34, P(RED))
        text(c, "= 18 JAM SEBULAN", 0, 0, 96, WHITE, "anton")
        c.restore()


def s_washer(c, t):  # 20.0 - 25.75  "Sekarang ada paket bulanan washer dryer Coway. RM89 je sebulan. Siap servis."
    e = env(t)
    text(c, "SEKARANG ADA", CX, 235, 80, WHITE, "anton", stroke=10, shadow=1, scale=pop(t, 20.2, 0.35))
    if t >= 20.84:
        rays(c, CX, 880, 20, 1200, t * 20, TEAL, (0.35 + 0.15 * e) * eo(prog(t, 20.84, 0.4)))
        rr = 160 + eo(prog(t, 20.84, 0.7)) * 900
        c.drawCircle(CX, 880, rr, P(WHITE, 0.7 * (1 - prog(t, 20.84, 0.7)), stroke=16))
        soft_circle(c, CX, 880, 560, TEAL, 0.45 + 0.25 * e)
        washer(c, CX, 900, pop(t, 20.84, 0.5) * (1.0 + 0.01 * math.sin(t * 3)), t, spin=1.0)
        text(c, "PAKET BULANAN", CX, 360, 118, YELLOW, "anton", stroke=14, shadow=1, scale=pop(t, 20.84, 0.4),
             glow=GOLD)
    if t >= 21.6:
        rrect(c, CX - 380, 1275, 760, 92, 46, P(WHITE, 0.95 * eo(prog(t, 21.6, 0.3))))
        text(c, "WASHER DRYER COWAY", CX, 1321, 52, INK, "black", scale=pop(t, 21.6, 0.35))
    if t >= 23.2:
        c.save()
        c.translate(820, 560)
        k = prog(t, 23.2, 0.18)
        sc = 2.4 - 1.4 * eo(k)
        c.rotate(-10 + math.sin(t * 2.5) * 3)
        c.scale(sc, sc)
        al = clamp(k * 3)
        c.saveLayerAlpha(None, int(al * 255))
        starburst(c, 0, 4, 170, 18, "#000000")
        starburst(c, 0, 0, 170, 18, RED, t * 12)
        text(c, "RM89", 0, -22, 112, WHITE, "anton")
        text(c, "SEBULAN", 0, 60, 42, YELLOW, "black")
        c.restore()
        c.restore()
        rng = np.random.default_rng(3)
        for i in range(18):
            ang = rng.uniform(0, 6.28)
            d = eo(prog(t, 23.25, 0.7)) * rng.uniform(180, 420)
            sparkle(c, 820 + math.cos(ang) * d, 560 + math.sin(ang) * d, rng.uniform(8, 18), YELLOW,
                    0.9 * (1 - prog(t, 23.25, 0.7)))
    if t >= 24.94:
        s = pop(t, 24.94, 0.35)
        c.save()
        c.translate(250, 560)
        c.rotate(8)
        c.scale(s, s)
        rrect(c, -160, -60, 320, 120, 60, P(GREEN))
        check(c, -95, 0, 58, eo(prog(t, 25.0, 0.3)), WHITE)
        text(c, "SERVIS", 35, 0, 60, WHITE, "anton")
        c.restore()


def s_rumah(c, t):  # 25.75 - 29.85  "Basuh kat rumah bila-bila masa. Tak payah keluar rumah lagi."
    text(c, "BASUH KAT RUMAH", CX, 250, 112, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 25.74, 0.4))
    house(c, CX, 1220, 640, 820, eio(prog(t, 25.74, 0.9)))
    washer(c, CX, 975, 0.62, t, spin=1.0)
    if t >= 26.98:
        f = eio(prog(t, 27.4, 0.5))
        sun_moon(c, CX + 330, 560, 62 * pop(t, 26.98, 0.35), f, t)
        text(c, "BILA-BILA MASA", CX, 395, 86, YELLOW, "anton", stroke=10, shadow=1, scale=pop(t, 26.98, 0.35),
             glow=GOLD)
    if t >= 28.3:
        s = pop(t, 28.3, 0.35)
        c.save()
        c.translate(CX - 330, 560)
        c.scale(s * 0.55, s * 0.55)
        car(c, 0, 0, 1.0)
        c.restore()
        cross(c, CX - 330, 550, 95, eo(prog(t, 28.64, 0.3)))
        text(c, "TAK PAYAH KELUAR", CX, 1300, 70, WHITE, "anton", stroke=10, shadow=1, scale=pop(t, 28.64, 0.35))


def s_banding(c, t):  # 29.85 - 32.1  "Kira sendiri, mana lagi jimat?"
    text(c, "KIRA SENDIRI", CX, 250, 120, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 29.96, 0.4))
    base = 1180
    full = 520
    for i, (lab, val, colr, x) in enumerate((("DOBI", 144, RED, CX - 210), ("PAKET COWAY", 89, TEAL, CX + 210))):
        g = eo(prog(t, 30.0 + i * 0.25, 0.6))
        h = full * val / 144 * g
        rrect(c, x - 140, base - h, 280, h + 10, 24, P(colr))
        rrect(c, x - 140, base - h, 280, 30, 15, P(WHITE, 0.25))
        n = int(round(val * g))
        text(c, f"RM{n}", x, base - h - 70, 100, colr if i == 0 else "#7FF0E6", "anton", stroke=10, shadow=1,
             alpha=clamp(g * 3))
        text(c, lab, x, base + 60, 56 if i == 0 else 46, WHITE, "black", alpha=clamp(g * 3))
    text(c, "SEBULAN", CX, base + 130, 40, "#BFD3DA", "black", alpha=eo(prog(t, 30.3, 0.3)))
    if t >= 30.82:
        text(c, "MANA LAGI JIMAT?", CX, 410, 104, YELLOW, "anton", stroke=12, shadow=1, scale=pop(t, 30.82, 0.4),
             glow=GOLD, rot=math.sin(t * 5) * 2)


def s_cta(c, t):  # 32.1 - end  "Nak tahu lebih? DM saya atau tekan link kat bio."
    e = env(t)
    rays(c, CX, 640, 20, 1100, t * 18, TEAL, 0.3 + 0.2 * e)
    soft_circle(c, CX, 640, 420, TEAL, 0.4 + 0.2 * e)
    washer(c, CX, 650, 0.68 * pop(t, 32.14, 0.45) * (1 + 0.015 * math.sin(t * 2)), t, spin=1.0)
    text(c, "NAK TAHU LEBIH?", CX, 230, 110, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 32.14, 0.4))
    R.button(c, CX, 1060, 760, 130, "DM SAYA", YELLOW, INK, "chat", pop(t, 33.22, 0.4), 33.6, t)
    R.button(c, CX, 1220, 760, 130, "LINK DI BIO", WHITE, INK, "link", pop(t, 34.08, 0.4), 34.56, t)
    if t >= 34.9:
        k = eo(prog(t, 34.9, 0.4))
        text(c, "PAKET BULANAN • SIAP SERVIS", CX, 1360, 44, "#BFE9E5", "black", alpha=k)


SCENES = [
    (0.0, 4.0, s_hook), (4.0, 7.85, s_dobi), (7.85, 11.0, s_anak), (11.0, 15.1, s_kira), (15.1, 20.0, s_lagi),
    (20.0, 25.75, s_washer), (25.75, 29.85, s_rumah), (29.85, 32.1, s_banding), (32.1, DUR + 1, s_cta),
]
XF = 0.25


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
    tmp = os.path.join(out_dir, "_wd_parts")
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
                    os.path.join(out_dir, "_wd_video_only.mp4")], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", os.path.join(out_dir, "_wd_video_only.mp4"))


if __name__ == "__main__":
    main()
