#!/usr/bin/env python3
"""Render 'Dua Cerita, Dua Ruang' (Coway air purifiers): a hand-drawn doodle story video,
1080x1920 @ 30 fps, with narration text that appears word by word in time with the voiceover.

    python3 video/render.py                      # full render -> output/_video_only.mp4
    python3 video/render.py --still 22.5 a.png   # one frame, for checking
    python3 video/render.py --sheet 0 99 3 s.jpg # contact sheet (every 3 s)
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

from draw import *  # noqa: F401,F403  (palette, easing, doodle toolkit)

W, H, FPS = 1080, 1920, 30
DUR = 99.5
NFRAMES = int(round(DUR * FPS))
CX = W / 2

# Name said at the very end ("Saya, ___ Coway."). Set SIGN_NAME="" to show just "Saya, Coway."
SIGN_NAME = os.environ.get("SIGN_NAME", "Epy x")

# ------------------------------------------------------------------ layout
BX, BY, BW, BH = 40, 760, 1000, 620       # the beige stage band
FOOT = 1345                               # where characters stand
TEXT_Y = 478                              # centre of the narration text block
LABEL_Y = 1478                            # labels under the band


def night_amount(t):
    return eio(prog(t, 13.7, 0.5)) * (1 - eio(prog(t, 17.35, 0.4)))


def draw_band(c, t):
    n = night_amount(t)
    c.drawPath(rr(BX, BY, BW, BH, 70), fill(mix(BAND, NAVY, n)))
    if n > 0:
        rng = np.random.default_rng(3)
        for i in range(22):
            x, y = rng.uniform(BX + 40, BX + BW - 40), rng.uniform(BY + 30, BY + 330)
            tw_ = 0.6 + 0.4 * math.sin(t * 3 + i)
            sparkle(c, x, y, rng.uniform(6, 12) * tw_, n, "#FFF2B0")


# ------------------------------------------------------------------ narration text
PHRASES = json.load(open(os.path.join(HERE, "captions.json"), encoding="utf-8"))
PROBLEM = {"harga", "sendiri", "kecil.", "batuk-batuk.", "lena.", "risau.", "alahan.", "bersin", "merah.",
           "pisahkan", "menderita"}
for p in PHRASES:
    ws = []
    for w in p["words"]:
        if "{NAME}" in w["w"]:
            if not SIGN_NAME:
                continue
            w["w"] = w["w"].replace("{NAME}", SIGN_NAME)
        ws.append(w)
    p["words"] = ws
    p["s"] = ws[0]["s"]
for i, p in enumerate(PHRASES):
    p["end"] = PHRASES[i + 1]["s"] - 0.26 if i + 1 < len(PHRASES) else DUR + 1


def emph_colour(w):
    return CORAL if w.lower() in PROBLEM else TEAL


_layout = {}


def layout(i):
    if i in _layout:
        return _layout[i]
    p = PHRASES[i]
    big = p["mode"] == "big"
    k = 1.0
    while True:
        size_n, size_e = (130 * k, 130 * k) if big else (88 * k, 92 * k)
        gap = 20 * k
        items = []
        for w in p["words"]:
            fnt, size = ("title", size_e) if (w["k"] or big) else ("hand", size_n)
            items.append([w, fnt, size, tw(w["w"], size, fnt)])
        lines, cur, cw = [], [], 0
        for it in items:
            add = it[3] + (gap if cur else 0)
            if cur and cw + add > 950:
                lines.append((cur, cw))
                cur, cw = [], 0
                add = it[3]
            cur.append(it)
            cw += add
        lines.append((cur, cw))
        if len(lines) <= 3 or k < 0.7:
            break
        k *= 0.9
    lh = (145 if big else 112) * k
    out = []
    y0 = TEXT_Y - (len(lines) - 1) * lh / 2
    for li, (its, lw) in enumerate(lines):
        x = CX - lw / 2
        for w, fnt, size, wd in its:
            out.append((w, fnt, size, x + wd / 2, y0 + li * lh, wd))
            x += wd + gap
    _layout[i] = out
    return out


def scribble_line(x0, x1, y, seed):
    rng = np.random.default_rng(seed)
    p = skia.Path().moveTo(x0, y + rng.uniform(-2, 2))
    n = max(3, int((x1 - x0) / 40))
    for j in range(1, n + 1):
        p.lineTo(x0 + (x1 - x0) * j / n, y + rng.uniform(-4, 4))
    return p


def draw_narration(c, t):
    for i, p in enumerate(PHRASES):
        if p["mode"] == "card" or not (p["s"] - 0.1 <= t < p["end"] + 0.15):
            continue
        out = 1 - prog(t, p["end"], 0.15)
        lift = -26 * prog(t, p["end"], 0.15)
        quote = p["mode"] == "quote"
        for j, (w, fnt, size, x, y, wd) in enumerate(layout(i)):
            ap = prog(t, w["s"] - 0.08, 0.14)
            if ap <= 0:
                continue
            a = eo(ap) * out
            sc = 0.8 + 0.2 * eob(ap)
            active = w["s"] - 0.05 <= t < w["e"] + 0.05
            if active:
                sc *= 1.0 + 0.06 * math.sin(prog(t, w["s"] - 0.05, w["e"] - w["s"] + 0.1) * math.pi)
            colr = INK
            if w["k"] or p["mode"] == "big":
                colr = emph_colour(w["w"]) if p["mode"] != "big" else (TEAL if j % 2 else INK)
            elif quote:
                colr = "#6A4C3B"
            yy = y + (1 - eo(ap)) * 24 + lift
            if w["k"] and p["mode"] != "big":
                f = prog(t, w["s"], max(0.2, w["e"] - w["s"]) + 0.15)
                if f > 0:
                    path = scribble_line(x - wd / 2 - 4, x + wd / 2 + 4, yy + size * 0.42, j + i * 31)
                    c.drawPath(partial(path, eo(f)), ink(8, colr, 0.45 * out))
            text(c, w["w"], x, yy, size, colr, fnt, a, sc)


CHAPTERS = [(0.25, 38.1, "KISAH 1  ·  AINA & AYAH"), (38.35, 72.3, "KISAH 2  ·  AMIR & LIANA"),
            (72.5, DUR + 1, "COWAY STUDIO & SUITE")]


def draw_chapter(c, t):
    for t0, t1, s in CHAPTERS:
        if not (t0 <= t < t1 + 0.3):
            continue
        k = pop(t, t0, 0.4) * (1 - eo(prog(t, t1, 0.3)))
        if k <= 0.01:
            continue
        w = tw(s, 40, "title") + 64
        c.save()
        c.translate(CX, 222)
        c.scale(k, k)
        c.rotate(-1.5)
        shape(c, rr(-w / 2, -34, w, 68, 34), INK, 0)
        text(c, s, 0, 2, 40, PAPER, "title")
        c.restore()


# ------------------------------------------------------------------ small helpers
def walk_x(t, t0, d, x0, x1):
    f = prog(t, t0, d)
    return x0 + (x1 - x0) * eio(f), (t * 2.4 if 0 < f < 1 else None)


def name_tag(c, t, t0, t1, label, x, y, tx, ty, colr=TEAL):
    a = fade(t, t0, t1, 0.2)
    k = pop(t, t0, 0.35)
    if a <= 0:
        return
    w = tw(label, 58, "title") + 50
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.rotate(-3)
    shape(c, rr(-w / 2, -40, w, 80, 18), WHITE, 5, a)
    text(c, label, 0, 2, 58, colr, "title", a)
    c.restore()
    arrow(c, x + (tx - x) * 0.15, y + 44, tx, ty, eo(prog(t, t0 + 0.1, 0.3)) * a, 5, INK, 0.2)


def label_below(c, t, t0, title, sub=None, x=CX, colr=TEAL, t1=1e9, size=78):
    k = pop(t, t0, 0.4)
    a = fade(t, t0, t1, 0.2)
    if k <= 0 or a <= 0:
        return
    c.save()
    c.translate(x, LABEL_Y)
    c.scale(k, k)
    c.rotate(-2)
    w = tw(title, size, "title") + 60
    shape(c, rr(-w / 2, -size * 0.62, w, size * 1.24, 24), colr, 5, a)
    text(c, title, 0, 3, size, WHITE, "title", a)
    if sub:
        text(c, sub, 0, size * 0.62 + 46, 52, INK, "hand", a)
    c.restore()


def talk(t, words):
    """Mouth flapping while any of the (start, end) word spans is being said."""
    for s, e in words:
        if s <= t < e:
            return "open" if int(t * 9) % 2 == 0 else "smile"
    return None


def bounce_in(t, t0, d=0.5, h=650):
    """Drop from above with a squash on landing. Returns (dy, squash)."""
    f = prog(t, t0, d)
    if f < 1:
        return -h * (1 - f * f), 1.0
    u = t - t0 - d
    return 0.0, 1 - 0.14 * math.exp(-u * 9) * math.cos(u * 26)


def hearts_rise(c, t, t0, x, y, n=5, seed=1, colr=CORAL, size=34):
    if t < t0:
        return
    rng = np.random.default_rng(seed)
    for i in range(n):
        st = t0 + i * 0.18
        f = prog(t, st, 1.6)
        if 0 < f < 1:
            hx_ = x + rng.uniform(-90, 90) + math.sin(f * 6 + i) * 14
            heart(c, hx_, y - f * 200, size * eob(min(1, f * 4)), 1 - f ** 3, colr)


def stamp(c, t, t0, x, y, f_draw, s=40):
    cross(c, x, y, s, eo(prog(t, t0, 0.3)) * f_draw)


# ------------------------------------------------------------------ scenes
def s_mesej(c, t):  # 0 - 3.3  "Minggu lepas, seorang pelanggan hantar mesej pada saya."
    k = pop(t, 0.0, 0.5)
    c.save()
    c.translate(CX, 1065)
    c.scale(k, k)
    c.rotate(math.sin(t * 2) * 2)
    phone(c, 0, 0, 1.15, 0, "#EAF7F8")
    # chat bubbles appear in the screen
    for i, (t0, side, w) in enumerate([(1.78, -1, 120), (2.12, -1, 90), (2.5, -1, 110)]):
        kk = pop(t, t0, 0.3)
        if kk > 0:
            y = -95 + i * 62
            c.save()
            c.translate(-62 + w / 2, y)
            c.scale(kk, kk)
            shape(c, rr(-w / 2, -22, w, 44, 16), WHITE, 3.5)
            for j in range(2):
                line(c, -w / 2 + 14, -6 + j * 13, w / 2 - 14 - j * 22, -6 + j * 13, 3, "#9AA7B4")
            c.restore()
    c.restore()
    # envelope flies in from the left and hits the phone
    f = prog(t, 1.0, 0.75)
    if 0 < f < 1:
        x = 120 + (CX - 120) * eio(f)
        y = 900 - math.sin(f * math.pi) * 120
        c.save()
        c.translate(x, y)
        c.rotate(-15 + 15 * f)
        shape(c, rr(-60, -40, 120, 80, 8), WHITE, 5)
        c.drawPath(poly([(-60, -40), (0, 8), (60, -40)], close=False), ink(4.5))
        c.restore()
    # notification badge + ding lines
    kb = pop(t, 2.02, 0.35)
    if kb > 0:
        c.save()
        c.translate(CX + 95 * k, 1065 - 175 * k)
        c.scale(kb, kb)
        shape(c, circle(0, 0, 34), CORAL, 5)
        text(c, "1", 0, 2, 52, WHITE, "title")
        c.restore()
        f = prog(t, 2.02, 0.5)
        for j in range(3):
            u = math.radians(-60 + j * 30)
            r0, r1 = 50 + 30 * f, 80 + 40 * f
            line(c, CX + 95 + math.cos(u) * r0, 890 + math.sin(u) * r0, CX + 95 + math.cos(u) * r1,
                 890 + math.sin(u) * r1, 5, INK, 1 - f)


def s_aina(c, t):  # 3.3 - 9.4  Aina, price, "boleh tak saya belikan untuk ayah?"
    x, wk = walk_x(t, 3.3, 0.65, -120, 360)
    eyes = "open"
    m = talk(t, [(6.64, 7.2), (7.48, 8.92)]) or "smile"
    person(c, t, "aina", x, FOOT, walk=wk, hold="phone_r", arms=((12, 12), (40, 140)), mouth=m, eyes=eyes,
           blush=t > 8.5)
    name_tag(c, t, 3.6, 4.6, "Aina", 720, 880, x + 70, head_y("aina", FOOT) - 30)
    # price tag that she didn't ask about
    a = fade(t, 5.4, 6.4, 0.2)
    if a > 0:
        k = pop(t, 5.4, 0.35)
        c.save()
        c.translate(760, 1090)
        c.scale(k, k)
        c.rotate(8)
        p = poly([(-120, -60), (90, -60), (140, 0), (90, 60), (-120, 60)])
        shape(c, p, "#FFF3C4", 5, a)
        shape(c, circle(95, 0, 11), BAND, 4, a)
        text(c, "RM ???", -20, 3, 62, INK, "title", a)
        c.restore()
        cross(c, 760, 1090, 105 * k, eo(prog(t, 5.84, 0.3)), CORAL, 14)
    # speech bubble: mini ayah + question mark, heart on "ayah"
    kb = pop(t, 6.55, 0.4) * (1 - prog(t, 9.2, 0.2))
    if kb > 0:
        c.save()
        c.translate(735, 975)
        c.scale(kb, kb)
        bubble(c, 0, 0, 380, 250, (-1, 1))
        head(c, t, "ayah", -60, 12, 0.85, eyes="open", mouth="smile")
        text(c, "?", 110, 0, 140, TEAL, "title")
        c.restore()
        if t > 8.58:
            heart(c, 905, 840, 60 * pop(t, 8.58, 0.4), 1 - prog(t, 9.2, 0.2))


def s_ayah(c, t):  # 9.4 - 13.9  "Ayah Aina dah pencen. Tinggal sendiri di kampung. Bilik tidurnya kecil."
    room = eio(prog(t, 12.5, 0.6))
    # kampung house appears behind
    kh = pop(t, 11.15, 0.45) * (1 - room)
    if kh > 0:
        c.save()
        c.translate(300, FOOT - 10)
        c.scale(kh, kh)
        house(c, 0, 0, 1.05)
        c.restore()
        for gx in (110, 480, 620, 900):
            c.drawPath(poly([(gx - 14, FOOT - 5), (gx - 6, FOOT - 34), (gx, FOOT - 8), (gx + 8, FOOT - 38),
                             (gx + 14, FOOT - 5)], close=False), ink(4, "#6E8F57", kh))
    # walls closing in: the small bedroom
    if room > 0:
        wl = 300 * room
        c.drawPath(rr(BX - 20, BY, wl + 20, BH, 0), fill("#D8CCBE"))
        c.drawPath(rr(BX + BW - wl, BY, wl + 20, BH, 0), fill("#D8CCBE"))
        line(c, BX + wl, BY + 10, BX + wl, BY + BH - 10, 6)
        line(c, BX + BW - wl, BY + 10, BX + BW - wl, BY + BH - 10, 6)
        bed(c, CX + 90, FOOT, 260, room)
        f = prog(t, 13.1, 0.35)
        for sd in (-1, 1):
            xx = CX + sd * 330
            arrow(c, xx + sd * 90, 860, xx - sd * 10, 860, eo(f), 6, CORAL, 0.0)
    x = 540 + 170 * eio(prog(t, 11.0, 0.5)) - 270 * room
    wk = t * 2.2 if 11.0 < t < 11.5 or 12.5 < t < 13.1 else None
    person(c, t, "ayah", x, FOOT, walk=wk, s=1.0 - 0.1 * room, mouth="smile",
           eyes="open", bob=math.sin(t * 2.5) * 2)
    name_tag(c, t, 9.45, 11.0, "Ayah Aina", 820, 890, x + 70, head_y("ayah", FOOT) - 20, MUSTARD)
    kp = pop(t, 10.18, 0.35) * (1 - prog(t, 10.95, 0.2))
    if kp > 0:
        c.save()
        c.translate(250, 1150)
        c.scale(kp, kp)
        c.rotate(-6)
        shape(c, rr(-115, -45, 230, 90, 20), "#FFF3C4", 5)
        text(c, "pencen", 0, 3, 62, INK, "title")
        c.restore()


def s_malam(c, t):  # 13.9 - 17.5  coughing at night, can't sleep
    window(c, 820, 930, 200, 170, night=1.0)
    moon(c, 190, 880, 46)
    dust(c, t, (BX + 60, BY + 120, BW - 120, 420), 26, 5, 0.85)
    bed(c, CX, FOOT, 560)
    pillow(c, CX - 185, FOOT - 165)
    cough = 0.0
    for t0 in (15.12, 15.4):
        if t0 <= t < t0 + 0.35:
            cough = math.sin((t - t0) / 0.35 * math.pi)
    if t < 15.0:
        eyes, mouth = "closed", "flat"
    elif t < 16.1:
        eyes, mouth = ("closed" if cough > 0.2 else "tired"), ("open" if cough > 0.2 else "wavy")
    else:
        eyes, mouth = "tired", "wavy"
    head(c, t, "ayah", CX - 190 + cough * 10, FOOT - 205 - cough * 22, 0.95, rot=-12 - cough * 8,
         eyes=eyes, mouth=mouth)
    blanket(c, CX + 45, FOOT, 400, breathe=math.sin(t * 2.2))
    # "uhuk!" coughs
    for t0, x, y, r in ((15.12, 420, 960, -12), (15.4, 560, 900, 10)):
        k = pop(t, t0, 0.3) * (1 - prog(t, 16.6, 0.3))
        if k > 0:
            text(c, "uhuk!", x, y, 66, CORAL, "title", 1, k, r)
            for j in range(3):
                line(c, x - 70 + j * 20, y + 40 + j * 6, x - 110 + j * 18, y + 70 + j * 10, 4, INK, k * 0.6)
    # can't sleep: tangled scribble over his head
    f = prog(t, 16.3, 0.7)
    if f > 0:
        rng = np.random.default_rng(9)
        p = skia.Path().moveTo(CX - 190, 900)
        for j in range(16):
            p.quadTo(CX - 190 + rng.uniform(-80, 80), 900 + rng.uniform(-50, 40),
                     CX - 190 + rng.uniform(-70, 70), 900 + rng.uniform(-45, 35))
        c.drawPath(partial(p, eo(f)), ink(5, INK))


def s_jauh(c, t):  # 17.5 - 21.1  Aina in the city, worried; can't often go back
    city(c, 250, FOOT - 5, 0.8)
    house(c, 830, FOOT - 5, 0.7)
    worry = prog(t, 18.82, 0.2)
    person(c, t, "aina", 290, FOOT, s=0.85, brow="worried" if worry > 0 else None,
           mouth="wavy" if worry > 0 else "flat", hold="phone_r", arms=((12, 12), (40, 140)))
    # sweat drop
    if worry > 0:
        y = 1000 + (t * 40 % 30)
        p = skia.Path().moveTo(380, y - 22).quadTo(396, y + 6, 380, y + 12).quadTo(364, y + 6, 380, y - 22)
        shape(c, p, "#9FD8F0", 3.5, worry)
    # dotted path: city -> kampung
    p = skia.Path().moveTo(420, 1000)
    p.quadTo(600, 820, 760, 990)
    f = eo(prog(t, 17.9, 0.9))
    dash = skia.Paint(ink(6, INK, 0.8))
    dash.setPathEffect(skia.DashPathEffect.Make([4, 22], 0))
    c.drawPath(partial(p, f), dash)
    if f >= 1:
        text(c, "jauh...", 600, 870, 54, INK, "hand", 1, 1, -6)
    cross(c, 595, 920, 46, eo(prog(t, 20.4, 0.3)), CORAL, 13)


def s_studio(c, t):  # 21.1 - 26.7  Coway Studio
    dy, sq = bounce_in(t, 21.75, 0.45)
    glow = prog(t, 22.3, 0.5)
    if t >= 21.75:
        product(c, "studio", 320, FOOT + dy, 470, sq=sq, glow=glow, t=t)
        clean_air(c, 320, FOOT - 470 + dy, 330, t, glow * 0.8)
        if t > 22.2:
            for i in range(5):
                u = i / 5 * 6.28 + t
                sparkle(c, 320 + math.cos(u) * 230, 1060 + math.sin(u) * 260, 14 * pop(t, 22.2 + i * 0.05),
                        1 - prog(t, 23.6, 0.4))
    label_below(c, t, 22.36, "COWAY STUDIO", x=320)
    items = [(23.24, "Muat bilik kecil"), (24.72, "Senyap"), (25.44, "Tak ganggu tidur")]
    for i, (t0, s) in enumerate(items):
        k = pop(t, t0 - 0.1, 0.35)
        if k <= 0:
            continue
        y = 930 + i * 135
        c.save()
        c.translate(575, y)
        c.scale(k, k)
        shape(c, rr(-30, -30, 60, 60, 10), WHITE, 5)
        text(c, s, 52, 2, 56, INK, "hand", 1, 1, 0, "l")
        c.restore()
        check(c, 580, y - 4, 52, eo(prog(t, t0 + 0.05, 0.3)), TEAL, 11)


def s_telefon(c, t):  # 26.7 - 33.1  a week later, ayah calls: slept through the night
    # calendar flip "+7 hari"
    ca = 1 - prog(t, 28.0, 0.3)
    if ca > 0:
        k = pop(t, 26.75, 0.35)
        c.save()
        c.translate(CX, 1060)
        c.scale(k * (1 - 0.3 * prog(t, 28.0, 0.3)), k * (1 - 0.3 * prog(t, 28.0, 0.3)))
        calendar(c, 0, 0, "+7", eo(prog(t, 27.0, 0.5)), ca)
        text(c, "hari", 0, 150, 60, INK, "title", ca)
        c.restore()
    if t < 28.0:
        return
    a = eo(prog(t, 28.0, 0.3))
    if a < 1:
        c.saveLayerAlpha(None, int(255 * a))
    happy = t > 32.12
    # ayah in his room with the Studio
    product(c, "studio", 115, FOOT, 300, glow=1.0, t=t)
    clean_air(c, 115, FOOT - 300, 210, t, 0.8, 0.6)
    m = talk(t, [(30.16, 32.88)]) or "smile"
    person(c, t, "ayah", 300, FOOT, s=0.9, hold="phone_ear", arms=((12, 12), (120, 175)), mouth=m,
           eyes="happy" if t > 30.1 else "open", blush=True)
    # Aina in the city
    person(c, t, "aina", 790, FOOT, s=0.9, hold="phone_ear", arms=((12, 12), (120, 175)), flip=True,
           eyes="happy" if happy else "open", mouth="grin" if happy else "smile", tears=0.8 if happy else 0,
           blush=happy)
    # signal waves between the phones
    for j in range(3):
        f = (t * 1.2 + j / 3) % 1
        x = 430 + f * 240
        c.drawPath(skia.Path().moveTo(x, 975).quadTo(x + 14, 1000, x, 1025), ink(5, TEAL, math.sin(f * math.pi)))
    # bubble from ayah: moon + Zzz + tick
    kb = pop(t, 30.1, 0.4)
    if kb > 0:
        c.save()
        c.translate(330, 865)
        c.scale(kb, kb)
        bubble(c, 0, 0, 300, 140, (-0.2, 1))
        moon(c, -85, 0, 34)
        text(c, "Zzz", 15, -2, 64, NAVY, "title")
        c.restore()
        check(c, 445, 840, 60, eo(prog(t, 32.12, 0.3)), TEAL, 12)
    if happy:
        hearts_rise(c, t, 32.3, 790, 930, 5, 2)
    if a < 1:
        c.restore()


CARD_WORDS = PHRASES[[p["mode"] for p in PHRASES].index("card")]["words"]


def s_kad(c, t):  # 33.1 - 38.2  "Hadiah paling mahal bukan barang. Tapi rasa tenang."
    dim = 1 - 0.75 * eo(prog(t, 34.25, 0.3))
    if dim < 1:
        c.saveLayerAlpha(None, int(255 * dim))
    person(c, t, "ayah", 610, FOOT, s=0.95, eyes="happy", mouth="grin", blush=True, arms=((12, 12), (35, 60)))
    person(c, t, "aina", 440, FOOT, s=0.9, eyes="happy", mouth="smile", blush=True, arms=((35, 60), (12, 12)))
    hearts_rise(c, t, 33.2, 525, 930, 4, 4)
    if dim < 1:
        c.restore()
    k = pop(t, 34.25, 0.45)
    if k <= 0:
        return
    frame_card(c, CX, 1070, 860, 440, 1.0, k)
    lines = [CARD_WORDS[0:3], CARD_WORDS[3:5], CARD_WORDS[5:8]]
    for li, ws in enumerate(lines):
        big = li == 2
        size = 96 if big else 70
        fnt = "title" if big else "hand"
        widths = [tw(w["w"], size, fnt) for w in ws]
        total = sum(widths) + 22 * (len(ws) - 1)
        x = CX - total / 2
        y = 975 + li * 90 + (16 if big else 0)
        for w, wd in zip(ws, widths):
            ap = prog(t, w["s"] - 0.08, 0.15)
            if ap > 0:
                colr = TEAL if big else INK
                text(c, w["w"], x + wd / 2, y + (1 - eo(ap)) * 18, size, colr, fnt, eo(ap) * min(1, k),
                     0.8 + 0.2 * eob(ap))
            x += wd + 22
    heart(c, CX, 1235, 40 * pop(t, 37.3, 0.4))


def s_amir(c, t):  # 38.2 - 43.9  chapter 2: Encik Amir and Liana (allergy)
    # chapter title card sweeping across the stage
    if t < 39.7:
        f_in, f_out = eo(prog(t, 38.2, 0.4)), eio(prog(t, 39.35, 0.35))
        x = -600 + 1140 * f_in + 1200 * f_out
        c.save()
        c.translate(x, 1060)
        c.rotate(-3)
        shape(c, rr(-400, -110, 800, 220, 40), WHITE, 6)
        text(c, "CERITA KEDUA", 0, 4, 120, TEAL, "title")
        c.restore()
    xa, wk = walk_x(t, 39.35, 0.7, 1200, 360)
    if t > 39.35:
        person(c, t, "amir", xa, FOOT, walk=wk, mouth="smile", arms=((12, 12), (12, 12)))
    name_tag(c, t, 40.45, 42.0, "Encik Amir", 760, 880, xa + 60, head_y("amir", FOOT) - 30, MUSTARD)
    xl, wl = walk_x(t, 41.35, 0.6, 1220, 720)
    if t > 41.35:
        allergy = prog(t, 42.85, 0.2)
        person(c, t, "liana", xl, FOOT, walk=wl, mouth="wavy" if allergy > 0 else "smile",
               red_nose=allergy > 0, brow="worried" if allergy > 0 else None)
        name_tag(c, t, 42.15, 43.9, "Liana", 860, 860, xl + 40, head_y("liana", FOOT) - 60, LILAC)
        if allergy > 0:
            hy = head_y("liana", FOOT)
            for j, (dx, dy) in enumerate(((-130, -40), (125, -60), (-110, 60), (135, 40))):
                k = pop(t, 42.88 + j * 0.06, 0.3)
                xx, yy = xl + dx, hy + dy
                p = poly([(xx - 14 * k, yy), (xx - 5 * k, yy - 12 * k), (xx + 5 * k, yy + 12 * k), (xx + 14 * k, yy)],
                         close=False)
                c.drawPath(p, ink(5, CORAL))


def s_kucing(c, t):  # 43.9 - 48.3  the cat plays, Liana sneezes, red eyes
    window(c, 840, 920, 190, 160)
    sofa(c, 760, FOOT, 380, "#C9B6E4")
    fur = prog(t, 44.4, 1.5)
    dust(c, t, (BX + 260, BY + 150, BW - 300, 380), 30, 11, fur)
    # yarn ball + cat chasing
    bx = 520 + math.sin(t * 2.4) * 120
    hop = abs(math.sin(t * 4.8)) * 60
    cat(c, t, bx + 120, FOOT, 0.95, "sit", flip=math.cos(t * 2.4) > 0, hop=hop)
    shape(c, circle(bx - 40, FOOT - 30, 30), CORAL, 5)
    c.drawPath(skia.Path().moveTo(bx - 60, FOOT - 40).quadTo(bx - 40, FOOT - 70, bx - 20, FOOT - 20), ink(3))
    sneeze = 46.7 <= t < 47.3
    red = prog(t, 47.36, 0.3)
    hrot = 0
    if sneeze:
        hrot = math.sin(prog(t, 46.7, 0.6) * math.pi) * 14
    person(c, t, "liana", 230, FOOT, hrot=hrot, eyes="closed" if sneeze else ("tired" if red > 0 else "open"),
           mouth="open" if sneeze else ("frown" if red > 0 else "flat"), red_nose=True, red_eyes=red,
           tears=red * 0.8, brow="worried")
    k = pop(t, 46.75, 0.3) * (1 - prog(t, 47.9, 0.3))
    if k > 0:
        text(c, "HACHUM!", 470, 905, 100, CORAL, "title", 1, k, -8)
        for j in range(6):
            u = math.radians(-50 + j * 20)
            r0 = 90 + 120 * prog(t, 46.75, 0.4)
            c.drawCircle(310 + math.cos(u) * r0, 1010 + math.sin(u) * r0 * 0.6, 6, fill("#9FD8F0", k))


def thought(c, t, x, y, k, contents):
    if k <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    bubble(c, 0, 0, 340, 220, (1 if x < CX else -1, 1), think=True)
    contents(c)
    c.restore()


def s_fikir(c, t):  # 48.3 - 54.1  Amir doesn't want to separate wife & cat, nor let her suffer
    person(c, t, "amir", CX, FOOT, arms=((12, 12), (40, 150)), brow="think",
           mouth="frown" if t > 52.6 else "flat", look=-1 if t < 51.4 else 1)

    def left(cc):
        head(cc, t, "liana", -70, 0, 0.75, eyes="happy", mouth="smile")
        cat(cc, t, 80, 70, 0.55)
        heart(cc, 5, -70, 34)
        f = prog(t, 49.04, 0.4)
        if f > 0:  # a crack would split them
            p = poly([(5, -100), (-10, -50), (15, -10), (-5, 40), (10, 95)], close=False)
            cc.drawPath(partial(p, eo(f)), ink(6, INK))

    def right(cc):
        head(cc, t, "liana", 0, 10, 0.8, eyes="tired", mouth="frown", red_nose=True, tears=0.8, brow="worried")
        # little rain cloud
        for dx, r in ((-40, 30), (0, 40), (40, 30)):
            cc.drawPath(circle(dx, -90, r), fill("#A6B1C2"))
        cc.drawPath(rr(-70, -95, 140, 36, 18), fill("#A6B1C2"))
        for j in range(3):
            yy = -50 + (t * 120 + j * 20) % 40
            line(cc, -30 + j * 30, yy, -36 + j * 30, yy + 14, 4, "#6FA8DC")

    thought(c, t, 235, 925, pop(t, 48.4, 0.4), left)
    stamp(c, t, 49.5, 235, 925, 1.0, 70)
    if t > 51.4:
        thought(c, t, 845, 925, pop(t, 51.45, 0.4), right)
        stamp(c, t, 52.6, 845, 925, 1.0, 70)


def living_room(c, t, a=1.0):
    window(c, 190, 930, 180, 160, a=a)
    window(c, 890, 930, 180, 160, a=a)
    sofa(c, CX, FOOT - 5, 520, "#C9B6E4", a)
    shape(c, rr(150, FOOT - 22, 780, 22, 11), "#E9C8A8", 0, a)  # rug


def s_ruang(c, t):  # 54.1 - 58.1  big living room: kids play, family gathers
    living_room(c, t)
    f = eo(prog(t, 54.9, 0.45))
    if f > 0:
        p = skia.Path().moveTo(CX - 420 * f, 840).lineTo(CX + 420 * f, 840)
        c.drawPath(p, ink(7, TEAL))
        for sd in (-1, 1):
            x = CX + sd * 420 * f
            line(c, x, 840, x - sd * 26, 822, 7, TEAL)
            line(c, x, 840, x - sd * 26, 858, 7, TEAL)
        k = pop(t, 55.0, 0.35)
        c.save()
        c.translate(CX, 840)
        c.scale(k, k)
        shape(c, rr(-80, -38, 160, 76, 20), PAPER, 4)
        text(c, "LUAS", 0, 2, 58, TEAL, "title")
        c.restore()
    j1 = abs(math.sin(t * 5)) * 40 if t > 55.9 else 0
    person(c, t, "kid1", 380, FOOT - j1, eyes="happy", mouth="grin", arms=((140, 150), (140, 150)))
    person(c, t, "kid2", 700, FOOT, eyes="happy", mouth="grin", arms=((40, 60), (40, 60)))
    bx = 540 + math.sin(t * 2.5) * 140
    by = FOOT - 60 - abs(math.sin(t * 5)) * 160
    shape(c, circle(bx, by, 28), CORAL, 5)
    c.drawPath(skia.Path().moveTo(bx - 28, by).quadTo(bx, by - 14, bx + 28, by), ink(3.5))
    k = pop(t, 56.9, 0.4)
    if k > 0:
        person(c, t, "amir", 170, FOOT, s=0.9 * k, mouth="smile", eyes="happy")
        person(c, t, "liana", 915, FOOT, s=0.9 * k, mouth="smile", eyes="happy")
    hearts_rise(c, t, 57.35, CX, 900, 6, 8)


def s_suite(c, t):  # 58.1 - 62.0  Coway Suite for the shared space
    living_room(c, t)
    suck = prog(t, 60.3, 1.4)
    dust(c, t, (BX + 80, BY + 110, BW - 160, 400), 30, 13, eo(prog(t, 58.1, 0.4)), suck, (CX, FOOT - 380))
    dy, sq = bounce_in(t, 59.3, 0.45)
    if t >= 59.3:
        glow = prog(t, 59.9, 0.5)
        product(c, "suite", CX, FOOT + 10 + dy, 440, sq=sq, glow=glow, t=t)
        clean_air(c, CX, FOOT - 430 + dy, 330, t, glow, 1.4, 5)
    label_below(c, t, 59.86, "COWAY SUITE", "Sesuai untuk ruang kongsi" if t > 61.0 else None)


def sofa_scene(c, t, liana_x=640):
    window(c, 190, 930, 180, 160)
    sofa(c, liana_x, FOOT - 5, 470, "#C9B6E4")


def s_lega(c, t):  # 62.0 - 72.4  Liana can sit in the living room again; Amir just smiles
    sofa_scene(c, t)
    product(c, "suite", 935, FOOT + 5, 330, glow=1.0, t=t)
    clean_air(c, 935, FOOT - 330, 230, t, 0.8, 0.7)
    # Liana sitting on the sofa, cat next to her
    m = talk(t, [(64.38, 66.58)])
    person(c, t, "liana", 560, FOOT - 105, s=0.92, eyes="happy" if t > 63.4 else "open", mouth=m or "smile",
           blush=True, arms=((25, 50), (25, 70)))
    shape(c, rr(400, FOOT - 150, 470, 80, 20), "#C9B6E4", 5)  # seat cushion over her legs
    cat(c, t, 760, FOOT - 135, 0.75, "sit", flip=True)
    if t > 64.4:
        hearts_rise(c, t, 64.4, 600, 880, 4, 6, size=30)
    # Amir comes in from the left
    xa, wk = walk_x(t, 66.5, 0.6, -150, 200)
    if t > 66.5:
        secret = t > 69.4
        person(c, t, "amir", xa, FOOT, walk=wk, eyes="wink" if secret else ("happy" if t > 67.2 else "open"),
               mouth="grin" if 67.2 < t < 69.4 else "smile", blush=t > 67.2)
        if secret:
            k = pop(t, 69.45, 0.4)
            c.save()
            c.translate(300, 860)
            c.scale(k, k)
            bubble(c, 0, 0, 170, 130, (-0.6, 1))
            text(c, "shh..", 0, 0, 54, INK, "title")
            c.restore()
            for i in range(4):
                u = t * 1.5 + i * 1.57
                sparkle(c, xa + math.cos(u) * 120, 1010 + math.sin(u) * 120, 13 * pop(t, 69.6 + i * 0.1), 1)
            heart(c, 420, 1000, 44 * pop(t, 71.26, 0.4))


def mini_pair(c, t, x, y, k, a_who, b_who):
    if k <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    head(c, t, a_who, -70, 0, 0.9, eyes="happy", mouth="smile")
    head(c, t, b_who, 70, 0, 0.9, eyes="happy", mouth="smile")
    heart(c, 0, -95, 40)
    c.restore()


def s_dua(c, t):  # 72.4 - 79.5  two stories, two spaces
    f = eo(prog(t, 72.45, 0.5))
    c.drawPath(partial(skia.Path().moveTo(CX, BY + 30).lineTo(CX, BY + BH - 30), f), ink(6, INK, 0.7))
    sw1, sw2 = prog(t, 74.3, 0.3), prog(t, 77.1, 0.3)
    mini_pair(c, t, 290, 1050, pop(t, 72.45, 0.4) * (1 - sw1), "aina", "ayah")
    mini_pair(c, t, 790, 1050, pop(t, 73.4, 0.4) * (1 - sw2), "amir", "liana")
    if t > 74.3:
        c.save()
        c.translate(290, 0)
        bed(c, -70, FOOT, 300, eo(sw1))
        pillow(c, -170, FOOT - 165, eo(sw1))
        c.restore()
        dy, sq = bounce_in(t, 74.35, 0.35, 400)
        product(c, "studio", 330, FOOT + dy, 380, sq=sq, glow=1, t=t)
        label_below(c, t, 74.4, "STUDIO", "bilik tidur", x=290, size=66)
    if t > 77.1:
        c.save()
        sofa(c, 760, FOOT - 5, 300, "#C9B6E4", eo(sw2))
        c.restore()
        dy, sq = bounce_in(t, 77.15, 0.35, 400)
        product(c, "suite", 820, FOOT + 5 + dy, 380, sq=sq, glow=1, t=t)
        label_below(c, t, 77.2, "SUITE", "ruang keluarga", x=790, size=66)


def s_vortex(c, t):  # 79.5 - 83.0  same Hyper Vortex tech, both quiet
    a = eo(prog(t, 79.5, 0.4))
    vortex(c, 330, 905, 210 * a, t, a)
    vortex(c, 760, 905, 210 * a, t + 0.7, a)
    product(c, "studio", 330, FOOT, 420, glow=1, t=t)
    product(c, "suite", 760, FOOT + 5, 420, glow=1, t=t)
    label_below(c, t, 80.55, "HYPER VORTEX", colr=NAVY)
    k = pop(t, 82.2, 0.35)
    if k > 0:
        c.save()
        c.translate(CX, 1090)
        c.scale(k, k)
        bubble(c, 0, 0, 230, 130, (0, 1))
        text(c, "shhh...", 0, 0, 58, TEAL, "title")
        c.restore()


def s_harga(c, t):  # 83.0 - 87.1  from RM49 a month
    product(c, "studio", 290, FOOT, 470, glow=1, t=t)
    clean_air(c, 290, FOOT - 470, 330, t, 0.7)
    k = pop(t, 84.05, 0.45)
    if k > 0:
        s = 1 + 1.2 * (1 - eo(prog(t, 84.05, 0.25)))
        c.save()
        c.translate(735, 1060)
        c.scale(k * s, k * s)
        c.rotate(-6 + math.sin(t * 2) * 2)
        shape(c, star_path(0, 0, 250, 205, 18, t * 6), MUSTARD, 6)
        text(c, "dari", 0, -110, 50, INK, "hand")
        text(c, "RM49", 0, 0, 150, WHITE, "title", 1, 1, 0, "c", 16, INK)
        text(c, "/bulan", 0, 108, 56, INK, "title")
        c.restore()
    a = fade(t, 85.75, 99, 0.3)
    if a > 0:
        text(c, "*Terma & syarat terpakai", CX, LABEL_Y, 50, INK, "hand", a)


def s_sayang(c, t):  # 87.1 - 92.1  someone you love deserves better air
    cast = [("ayah", 175), ("aina", 395), ("liana", 680), ("amir", 900)]
    good = t > 90.6
    for i, (who, x) in enumerate(cast):
        k = pop(t, 87.15 + i * 0.12, 0.4)
        if k > 0:
            person(c, t, who, x, FOOT, s=0.82 * k, eyes="happy" if good or t > 89.0 else "open",
                   mouth="grin" if good else "smile", blush=t > 89.0)
        if t > 88.9:
            heart(c, x, 860, 44 * pop(t, 88.9 + i * 0.1, 0.4))
    # breeze of clean air sweeping across
    f = prog(t, 90.6, 1.2)
    if f > 0:
        for j in range(4):
            p = skia.Path()
            y0 = 900 + j * 90
            for i in range(40):
                u = i / 39
                x = BX + u * BW
                y = y0 + math.sin(u * 9 + t * 4 + j) * 18
                p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
            c.drawPath(partial(p, eo(f)), ink(6, TEAL, 0.65))
        for i in range(8):
            sparkle(c, BX + 80 + i * 120, 860 + (i % 3) * 160, 14 * pop(t, 91.0 + i * 0.05), 1, MUSTARD)


def s_dm(c, t):  # 92.1 - 95.6  DM me; installation all over Malaysia
    move = eio(prog(t, 92.9, 0.45))
    k = pop(t, 92.1, 0.45)
    if k > 0:
        x, y = CX + (790 - CX) * move, 1040 + (880 - 1040) * move
        s = k * (1 - 0.55 * move)
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        c.rotate(-4)
        bubble(c, 0, 0, 420, 260, (-0.8, 1), colr=TEAL)
        text(c, "DM", 0, 0, 170, WHITE, "title")
        c.restore()
    if t > 93.0:
        vx = -320 + (CX + 30 + 320) * eo(prog(t, 93.0, 1.2))
        van(c, vx, FOOT - 10, 0.95, t)
        for i, (px, py) in enumerate(((130, 900), (300, 840), (470, 920), (640, 860), (940, 990))):
            pin(c, px, py, pop(t, 94.1 + i * 0.12, 0.35), [CORAL, TEAL, MUSTARD, CORAL, TEAL][i])
        label_below(c, t, 94.6, "SELURUH MALAYSIA", colr=CORAL)


def s_akhir(c, t):  # 95.6 - end  closing card
    k = pop(t, 95.6, 0.5)
    product(c, "studio", 175, FOOT - 20, 360 * min(1, k), glow=1, t=t)
    product(c, "suite", 905, FOOT - 15, 360 * min(1, k), glow=1, t=t)
    frame_card(c, CX, 1040, 600, 380, 1.0, k)
    if k > 0:
        c.save()
        c.translate(CX, 1040)
        c.scale(k, k)
        text(c, "coway", 0, -85, 140, INK, "title")
        text(c, "Studio  ·  Suite", 0, 30, 58, TEAL, "title")
        text(c, "DM saya untuk pemasangan", 0, 112, 46, INK, "hand")
        c.restore()
    for i in range(6):
        u = t * 0.8 + i * 1.047
        sparkle(c, CX + math.cos(u) * 380, 1040 + math.sin(u) * 260, 14 * pop(t, 96.0 + i * 0.1), 1)
    hearts_rise(c, t, 96.2, CX, 830, 5, 12, size=30)
    a = eo(prog(t, 96.0, 0.4))
    if a > 0:
        label_below(c, t, 96.0, f"DM {SIGN_NAME} Coway" if SIGN_NAME else "DM SAYA", colr=TEAL)


SCENES = [
    (0.0, 3.3, s_mesej), (3.3, 9.4, s_aina), (9.4, 13.9, s_ayah), (13.9, 17.5, s_malam),
    (17.5, 21.1, s_jauh), (21.1, 26.7, s_studio), (26.7, 33.1, s_telefon), (33.1, 38.2, s_kad),
    (38.2, 43.9, s_amir), (43.9, 48.3, s_kucing), (48.3, 54.1, s_fikir), (54.1, 58.1, s_ruang),
    (58.1, 62.0, s_suite), (62.0, 72.4, s_lega), (72.4, 79.5, s_dua), (79.5, 83.0, s_vortex),
    (83.0, 87.1, s_harga), (87.1, 92.1, s_sayang), (92.1, 95.6, s_dm), (95.6, DUR + 1, s_akhir),
]
XF = 0.28  # cross-fade

# ------------------------------------------------------------------ frame
_rng = np.random.default_rng(7)
_n = _rng.integers(0, 256, (H // 2, W // 2), dtype=np.uint8)
GRAIN = skia.Image.fromarray(np.stack([_n, _n, _n, np.full_like(_n, 255)], -1), colorType=skia.kRGBA_8888_ColorType)


def draw_frame(c, frame):
    t = frame / FPS
    set_boil(frame)
    c.clear(col(PAPER))
    draw_band(c, t)
    c.save()
    c.clipRect(skia.Rect.MakeLTRB(BX, 0, BX + BW, H))
    for i, (t0, t1, fn) in enumerate(SCENES):
        if not (t0 <= t < t1 + XF):
            continue
        a = 1.0
        if i > 0 and t < t0 + XF:
            a = eo(prog(t, t0, XF))
        if a < 1:
            c.saveLayerAlpha(None, int(255 * a))
            fn(c, t)
            c.restore()
        else:
            fn(c, t)
    c.restore()
    draw_narration(c, t)
    draw_chapter(c, t)
    # paper grain
    p = skia.Paint(BlendMode=skia.BlendMode.kMultiply)
    p.setAlphaf(0.045)
    c.drawImageRect(GRAIN, skia.Rect.MakeWH(W, H), SAMP, p)
    # fade in / out
    k = 1 - prog(t, 0, 0.25) if t < 0.25 else prog(t, DUR - 0.6, 0.6)
    if k > 0:
        c.drawRect(skia.Rect.MakeWH(W, H), fill(PAPER, k))


def make_surface():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    return buf, surf


def render_range(args):
    start, end, path = args
    buf, surf = make_surface()
    c = surf.getCanvas()
    ff = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in range(start, end):
        draw_frame(c, f)
        surf.flushAndSubmit()
        ff.stdin.write(buf.tobytes())
    ff.stdin.close()
    ff.wait()
    return path


def still(t, path=None):
    buf, surf = make_surface()
    draw_frame(surf.getCanvas(), int(round(t * FPS)))
    surf.flushAndSubmit()
    im = Image.fromarray(buf[..., :3].copy())
    if path:
        im.save(path)
    return im


def sheet(t0, t1, step, path, cols=6):
    ts = list(np.arange(t0, t1, step))
    ims = [still(float(t)).resize((270, 480)) for t in ts]
    rows = math.ceil(len(ims) / cols)
    out = Image.new("RGB", (cols * 270, rows * 500), "white")
    from PIL import ImageDraw
    d = ImageDraw.Draw(out)
    for i, (im, t) in enumerate(zip(ims, ts)):
        x, y = (i % cols) * 270, (i // cols) * 500
        out.paste(im, (x, y))
        d.text((x + 6, y + 482), f"{t:.1f}s", fill="black")
    out.save(path, quality=88)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        still(float(sys.argv[2]), sys.argv[3])
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--sheet":
        sheet(float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5])
        return
    out_dir = os.path.join(REPO, "output")
    tmp = os.path.join(out_dir, "_parts")
    os.makedirs(tmp, exist_ok=True)
    n = os.cpu_count() or 4
    per = math.ceil(NFRAMES / (n * 4))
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
