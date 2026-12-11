"""The storyboard: every page of the board and every element on it, timed to the voiceover words.

Times come from captions.json through W("word", near_time), so an element starts on the word it
illustrates. Page-local coordinates: x 0..1080, y 0..1360 (the camera puts y=0 at screen y=110).
"""
import json
import os

import numpy as np
import skia
from PIL import Image as PILImage

import icons as I
from engine import (PH, PW, Highlight, Image, Page, Sparkle, Stamp, Stroke, Text, arrow_path, check_path,
                    cross_path, line_path, rect_path, underline_path)
from gfx import GREEN, INK, NAVY, ORANGE, PURPLE, RED, TEAL, tw

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
VOICE = os.path.join(REPO, "assets", "papan", "voiceover.mp3")
VOICE_OFFSET = 0.0
VOICE_END = 127.09
DUR = 131.0
OVERVIEW_T = 127.0     # camera pulls back to show the whole board

WORDS = json.load(open(os.path.join(HERE, "captions.json")))
GREY = "#8A8F9C"


def W(word, near):
    """Start time of the caption word that begins with `word` closest to `near`."""
    word = word.lower()
    best = None
    for w in WORDS:
        k = w["w"].lower().strip(".,?")
        if k.startswith(word):
            d = abs(w["s"] - near)
            if best is None or d < best[0]:
                best = (d, w["s"])
    assert best is not None and best[0] < 1.6, (word, near, best)
    return best[1]


def WE(word, near):
    """End time of that word."""
    word = word.lower()
    best = None
    for w in WORDS:
        k = w["w"].lower().strip(".,?")
        if k.startswith(word):
            d = abs(w["s"] - near)
            if best is None or d < best[0]:
                best = (d, w["e"])
    return best[1]


def load_img(name, max_h=900):
    im = PILImage.open(os.path.join(REPO, "assets", "papan", name)).convert("RGBA")
    a = np.asarray(im)[..., 3]
    ys, xs = np.where(a > 8)
    im = im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    arr = np.ascontiguousarray(np.asarray(im))
    # premultiply for skia
    f = arr[..., 3:4].astype(np.float32) / 255
    pm = arr.copy()
    pm[..., :3] = (arr[..., :3] * f).astype(np.uint8)
    return skia.Image.fromarray(pm, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)


IMG_COWAY = load_img("kerusi-coway.png")
IMG_BRANDO = load_img("kerusi-brand-o.png")

TINTS = ["#FFD5BF", "#E0D3FF", "#C4F0DA", "#C9E5FF", "#FFEA9E", "#FFD0E4",
         "#FFDDB0", "#BFEFEA", "#E8D5FF", "#FFF0C4", "#FFD3D3", "#FFE07A"]

PAGES = []


def page(t_in):
    pg = Page(len(PAGES), TINTS[len(PAGES)], t_in)
    PAGES.append(pg)
    return pg


# ------------------------------------------------------------------ helpers
def tx(pg, t, x, y, s, size=60, colr=NAVY, fnt="hand", **kw):
    return pg.add(Text(t, x, y, s, size, colr, fnt, **kw))


def st(pg, t, path, colr=NAVY, width=7, **kw):
    return pg.add(Stroke(t, path, colr, width, **kw))


def box(pg, t, el, colr, pad=(26, 14), dur=0.4, r=12):
    x0 = el.left - pad[0]
    w = el.w + 2 * pad[0]
    h = el.size * 1.05 + 2 * pad[1]
    return st(pg, t, rect_path(x0, el.y - h / 2, w, h, r), colr, 6, dur=dur, seed=int(t * 10))


def strike(pg, t, el, colr=RED, dur=0.22):
    return st(pg, t, line_path((el.left - 12, el.y + 4), (el.left + el.w + 12, el.y - 6)), colr, 8, dur=dur,
              sound="buzz", hard=True)


def under(pg, t, el, colr, dur=0.25, dy=None):
    y = el.y + (dy if dy is not None else el.size * 0.55)
    return st(pg, t, underline_path(el.left - 6, el.left + el.w + 6, y, 10), colr, 7, dur=dur)


def hilite(pg, t, el, colr="y", dur=0.3):
    return pg.add(Highlight(t, el.left - 14, el.y + el.size * 0.06, el.left + el.w + 14, el.size * 0.78, colr, dur))


def check(pg, t, x, y, s=50, colr=GREEN):
    return st(pg, t, check_path(x, y, s), colr, 9, dur=0.22, sound="ding", wob=0.6)


def cross(pg, t, x, y, s=44, colr=RED):
    return st(pg, t, cross_path(x, y, s), colr, 9, dur=0.22, wob=0.5)


def build():
    # ============ P0  hook: tired after work, dreams of a massage chair, price makes you dizzy
    p = page(0.0)
    a = tx(p, 0.0, 540, 80, "balik kerja...", 84, NAVY, dur=0.65)
    st(p, 0.70, I.person(300, 780, 430, "tired"), INK, 8, dur=1.05)
    p.add(Stamp(W("roboh", 1.9) - 0.05, 300, 890, "NAK ROBOH!", RED, 62, rot=-5))
    st(p, 2.05, I.drops(400, 430, 0.8), TEAL, 6, dur=0.3)
    st(p, W("terfikir", 3.3) - 0.35, I.thought(735, 360, 285, 185, 395, 470), PURPLE, 7, dur=0.75)
    st(p, W("kerusi", 4.5) - 0.12, I.chair(720, 350, 0.95), NAVY, 7, dur=0.85)
    b = tx(p, W("best", 5.9) - 0.04, 885, 455, "best!", 70, GREEN, "brush", rot=-8)
    st(p, 6.15, I.heart(930, 330, 42), RED, 6, dur=0.25, fill="#FF8FA8")
    p.add(Sparkle(6.05, 885, 445, 90, "#FFB800"))
    st(p, W("harga", 7.6) - 0.35, I.tag(720, 760, 0.9), ORANGE, 7, dur=0.45)
    tx(p, 7.85, 665, 762, "RM???", 64, RED, "brush", dur=0.35)
    st(p, W("pening", 8.5) - 0.15, I.spiral(255, 255, 46), ORANGE, 6, dur=0.25, wob=0)
    st(p, W("pening", 8.5) + 0.1, I.spiral(345, 240, 40), ORANGE, 6, dur=0.25, wob=0)
    p.add(Stamp(W("pening", 8.5) + 0.05, 720, 960, "PENING!", RED, 76, rot=6))

    # ============ P1  Brand O: RM3k-7k, high-end tens of thousands, pay all at once
    p = page(9.3)
    t = W("kerusi", 9.65)
    tx(p, t, 540, 40, "kerusi urut", 56, NAVY, dur=0.45)
    a = tx(p, W("brand", 10.14) - 0.12, 540, 135, "BRAND O", 104, RED, "brush", dur=0.42)
    box(p, a.t1 + 0.05, a, RED)
    p.add(Image(W("O", 10.3) + 0.05, IMG_BRANDO, 285, 480, 300, rot=-4))
    tx(p, W("jenama", 10.84) + 0.1, 540, 228, "& jenama lain sama jenis", 44, INK, "handr", dur=0.8)
    tx(p, W("biasanya", 11.78), 770, 345, "biasanya:", 50, NAVY, dur=0.45)
    st(p, W("sekitar", 12.48), I.banknote(770, 440, 190, 100), GREEN, 6, dur=0.45)
    a = tx(p, W("RM3", 13.0) - 0.05, 770, 560, "RM3,000", 88, RED, "brush", dur=0.55, sound="chaching")
    tx(p, W("sampai", 13.64), 770, 632, "hingga", 42, INK, "handr", dur=0.35)
    b = tx(p, W("RM7", 14.16) - 0.05, 770, 712, "RM7,000", 88, RED, "brush", dur=0.6, sound="chaching")
    tx(p, W("model", 15.74) - 0.1, 400, 850, "model canggih?", 58, NAVY, dur=0.7)
    st(p, W("cecah", 17.2) - 0.1, I.arrow_up(830, 850, 110), ORANGE, 9, dur=0.3)
    c = tx(p, W("belasan", 17.6) - 0.05, 540, 960, "BELASAN RIBU!", 100, RED, "brush", dur=0.6)
    hilite(p, c.t1, c, "y")
    a = tx(p, W("kena", 18.48), 300, 1110, "kena bayar", 62, NAVY, dur=0.5)
    p.add(Stamp(W("sekaligus", 19.26) - 0.02, 730, 1110, "SEKALIGUS!", RED, 64, rot=-6))

    # ============ P2  Coway: no full payment, 5-year plan, RM145 / RM125, rebate RM20 x 3 months
    p = page(20.6)
    tx(p, W("sekarang", 20.86), 540, 38, "sekarang, tengok pula...", 46, NAVY, "handr", dur=0.9)
    a = tx(p, W("coway", 21.9) - 0.1, 540, 125, "COWAY MASSAGE CHAIR", 84, GREEN, "brush", dur=0.95)
    box(p, a.t1 + 0.03, a, GREEN, dur=0.35)
    p.add(Image(W("massage", 22.36) + 0.05, IMG_COWAY, 265, 440, 330, rot=3, glow="#7DFFC0"))
    tx(p, W("tak", 23.06) + 0.05, 770, 245, "tak perlu", 46, INK, "handr", dur=0.35)
    a = tx(p, W("bayar", 23.74) - 0.05, 770, 315, "bayar penuh", 62, INK, dur=0.45)
    strike(p, a.t1 + 0.02, a)
    st(p, W("pakej", 24.72) - 0.1, I.calendar(655, 425, 0.6), GREEN, 6, dur=0.4)
    tx(p, W("5", 25.2) - 0.05, 850, 425, "5 TAHUN", 74, GREEN, "brush", dur=0.45)
    a = tx(p, W("bayar", 25.94) - 0.05, 775, 525, "bayar bulanan je!", 54, NAVY, dur=0.65)
    hilite(p, a.t1 + 0.02, a, "g")
    # card: with service
    st(p, W("kalau", 26.84) - 0.05, rect_path(70, 640, 445, 300, 26), GREEN, 7, dur=0.45)
    tx(p, W("servis", 27.64) - 0.1, 292, 700, "dengan servis", 46, NAVY, dur=0.45)
    tx(p, W("RM145", 28.4) - 0.05, 292, 800, "RM145", 104, GREEN, "brush", dur=0.9, sound="chaching")
    tx(p, W("sebulan", 29.52), 292, 885, "sebulan", 44, INK, "handr", dur=0.35)
    # card: without service
    st(p, W("kalau", 30.24) - 0.05, rect_path(565, 640, 445, 300, 26), TEAL, 7, dur=0.45)
    tx(p, W("perlukan", 30.88), 787, 700, "tanpa servis", 46, NAVY, dur=0.45)
    tx(p, W("RM125", 31.74) - 0.05, 787, 800, "RM125", 104, TEAL, "brush", dur=0.8, sound="chaching")
    tx(p, W("sebulan", 32.6), 787, 885, "sebulan", 44, INK, "handr", dur=0.35)
    # rebate badge
    st(p, W("ada", 34.38) - 0.25, I.starburst(285, 1140, 165), ORANGE, 7, dur=0.5, fill="#FFE45C")
    tx(p, W("rebat", 34.72) - 0.05, 285, 1105, "REBAT", 62, RED, "brush", dur=0.35)
    tx(p, W("RM20", 35.08), 285, 1180, "RM20", 76, RED, "brush", dur=0.45)
    p.add(Sparkle(35.5, 285, 1140, 175, "#FF8A00"))
    tx(p, W("untuk", 35.74), 735, 1100, "untuk 3 bulan", 56, NAVY, dur=0.6)
    a = tx(p, W("pertama", 36.7) - 0.1, 735, 1180, "pertama!", 60, PURPLE, "brush", dur=0.4)

    # ============ P3  X-Trade: swap your old chair, lower monthly price RM130 / RM112
    p = page(37.4)
    tx(p, W("kalau", 36.95) + 0.7, 540, 38, "dah ada kerusi urut lama?", 46, NAVY, "handr", dur=0.6)
    st(p, W("kerusi", 38.16) - 0.05, I.old_chair(230, 430, 1.05), GREY, 7, dur=0.65)
    tx(p, W("lama", 38.66), 230, 605, "kerusi lama", 46, GREY, dur=0.4)
    a = tx(p, W("X-Trade", 39.72) - 0.35, 540, 140, "X-TRADE", 112, PURPLE, "brush", dur=0.55)
    box(p, a.t1 + 0.02, a, PURPLE, dur=0.3)
    p.add(Sparkle(a.t1 + 0.1, 540, 140, 200, "#B57BFF"))
    st(p, W("tukar", 40.12) + 0.05, arrow_path(375, 430, 610, 430, 30, -0.12), ORANGE, 9, dur=0.4)
    tx(p, W("tukar", 40.12) + 0.35, 492, 345, "tukar", 46, ORANGE, dur=0.3)
    p.add(Image(W("kerusi", 40.88), IMG_COWAY, 820, 440, 270, rot=-3, glow="#9FD0FF"))
    a = tx(p, W("bayaran", 41.62) - 0.05, 470, 690, "bayaran lebih RENDAH", 62, GREEN, dur=0.95)
    st(p, a.t1 + 0.02, I.arrow_down(905, 690, 90), GREEN, 9, dur=0.25)
    st(p, W("RM130", 42.94) - 0.4, rect_path(70, 790, 445, 340, 26), GREEN, 7, dur=0.35)
    o = tx(p, W("RM130", 42.94) - 0.05, 292, 845, "RM145", 50, GREY, dur=0.25)
    strike(p, o.t1, o, RED, 0.15)
    tx(p, o.t1 + 0.18, 292, 945, "RM130", 104, GREEN, "brush", dur=0.65, sound="chaching")
    tx(p, W("sebulan", 43.98), 292, 1025, "sebulan", 44, INK, "handr", dur=0.35)
    tx(p, W("dengan", 44.88) - 0.05, 292, 1085, "dengan servis", 44, NAVY, dur=0.55)
    st(p, W("atau", 45.6), rect_path(565, 790, 445, 340, 26), TEAL, 7, dur=0.35)
    o = tx(p, W("RM112", 46.22) - 0.25, 787, 845, "RM125", 50, GREY, dur=0.22)
    strike(p, o.t1, o, RED, 0.12)
    tx(p, W("RM112", 46.22) + 0.12, 787, 945, "RM112", 104, TEAL, "brush", dur=0.6, sound="chaching")
    tx(p, W("sebulan", 46.9) + 0.05, 787, 1025, "sebulan", 44, INK, "handr", dur=0.35)
    tx(p, W("tanpa", 47.74) - 0.05, 787, 1085, "tanpa servis", 44, NAVY, dur=0.55)

    # ============ P4  total over 5 years, then: what's good about paying monthly?
    p = page(49.0)
    tx(p, W("kalau", 49.38), 540, 40, "kalau kira jumlah...", 48, NAVY, "handr", dur=0.8)
    st(p, W("kira", 50.0) - 0.1, I.calc(140, 150, 0.75), PURPLE, 6, dur=0.4)
    a = tx(p, W("5", 50.62) - 0.08, 560, 150, "5 TAHUN", 108, NAVY, "brush", dur=0.45)
    box(p, a.t1 + 0.02, a, NAVY, dur=0.3)
    tx(p, W("kira-kira", 51.16) - 0.05, 540, 285, "tanpa servis:  RM125 x 60 bulan", 46, INK, "handr", dur=0.7)
    a = tx(p, W("RM7,500", 51.92) - 0.02, 540, 380, "= RM7,500", 104, TEAL, "brush", dur=0.75, sound="chaching")
    tx(p, W("sampai", 52.86) - 0.05, 540, 520, "dengan servis:  RM145 x 60 bulan", 46, INK, "handr", dur=0.75)
    b = tx(p, W("RM8,700", 53.68) - 0.02, 540, 615, "= RM8,700", 104, GREEN, "brush", dur=0.8, sound="chaching")
    hilite(p, b.t1 + 0.05, b, "y")
    st(p, W("cuba", 56.06) - 0.3, I.bulb(540, 860, 0.95), ORANGE, 7, dur=0.55, fill="#FFF3A0")
    p.add(Sparkle(W("fikir", 56.38) + 0.1, 540, 820, 150, "#FFB000"))
    a = tx(p, W("kebaikan", 56.74) - 0.05, 540, 1060, "kebaikan bayar bulanan", 66, PURPLE, dur=1.2)
    tx(p, W("apa", 58.22) - 0.37, 540, 1170, "ni apa?", 84, RED, "brush", dur=0.35)

    # ============ P5  benefit 1 (savings, flexible, rest from month one) and 2 (fixed payment)
    p = page(58.6)
    st(p, W("pertama", 58.86) - 0.05, I.circle(105, 95, 48), PURPLE, 7, dur=0.25, fill="#D9C7FF")
    tx(p, W("pertama", 58.86) + 0.15, 105, 98, "1", 64, PURPLE, "brush", dur=0.15)
    tx(p, W("pertama", 58.86) + 0.3, 185, 98, "PERTAMA", 70, PURPLE, "brush", align="l", dur=0.4)
    st(p, W("duit", 59.6) - 0.05, I.piggy(855, 230, 0.8), "#E0457B", 6, dur=0.5, fill="#FFC2D8")
    tx(p, W("simpanan", 60.12) - 0.05, 80, 225, "simpanan tak keluar", 54, NAVY, align="l", dur=0.85)
    a = tx(p, W("banyak", 61.32) - 0.05, 80, 305, "banyak sekaligus", 54, NAVY, align="l", dur=0.7)
    tx(p, W("kewangan", 62.32), 80, 405, "kewangan lebih", 54, NAVY, align="l", dur=0.75)
    a = tx(p, W("fleksibel", 63.56) - 0.12, 80 + tw("kewangan lebih ", 54), 405, "FLEKSIBEL!", 70, GREEN, "brush",
           align="l", dur=0.45)
    hilite(p, a.t1, a, "g")
    tx(p, W("mula", 65.18) - 0.15, 80, 510, "boleh rehat dari", 54, NAVY, align="l", dur=0.6)
    a = tx(p, W("bulan", 66.02) - 0.1, 80, 590, "bulan pertama", 62, ORANGE, "brush", align="l", dur=0.55)
    st(p, W("berehat", 65.52), I.zzz(780, 560, 1.1), ORANGE, 7, dur=0.35)
    st(p, a.t1 + 0.05, I.heart(955, 470, 44), RED, 6, dur=0.2, fill="#FF8FA8")
    # benefit 2
    st(p, W("kedua", 67.49) - 0.05, I.circle(105, 745, 48), PURPLE, 7, dur=0.25, fill="#D9C7FF")
    tx(p, W("kedua", 67.49) + 0.15, 105, 748, "2", 64, PURPLE, "brush", dur=0.15)
    tx(p, W("kedua", 67.49) + 0.3, 185, 748, "KEDUA", 70, PURPLE, "brush", align="l", dur=0.35)
    tx(p, W("bayaran", 67.84), 80, 870, "bayaran", 58, NAVY, align="l", dur=0.4)
    a = tx(p, W("tetap", 68.6) - 0.1, 80 + tw("bayaran ", 58), 870, "TETAP", 78, GREEN, "brush", align="l", dur=0.35)
    under(p, a.t1, a, GREEN)
    tx(p, W("kau", 69.0), 80, 985, "tahu berapa nak bayar", 46, INK, "handr", align="l", dur=0.8)
    st(p, W("kena", 70.2) - 0.3, I.bars(640, 1030, 6, 38, 18, 100), TEAL, 7, dur=0.7)
    tx(p, W("setiap", 70.68) + 0.1, 800, 1080, "sama setiap bulan", 40, TEAL, "handr", dur=0.5)
    a = tx(p, W("senang", 71.24), 150, 1185, "senang rancang bajet", 64, NAVY, align="l", dur=1.0)
    check(p, a.t1 + 0.05, 95, 1180, 56)

    # ============ P6  servis: we sit, lie, sweat -> dirty, smelly, motor problems
    p = page(73.2)
    a = tx(p, W("pasal", 73.76) - 0.1, 500, 115, "PASAL SERVIS", 104, NAVY, "brush", dur=0.65)
    st(p, a.t1 + 0.03, I.wrench(905, 115, 0.62), ORANGE, 7, dur=0.35)
    tx(p, W("kerusi", 74.6), 540, 245, "kerusi urut ni kita...", 48, INK, "handr", dur=0.9)
    st(p, W("duduk", 75.92) - 0.2, I.person(200, 470, 190, "sit"), NAVY, 6, dur=0.4)
    tx(p, W("duduk", 75.92) + 0.22, 200, 525, "duduk", 50, NAVY, dur=0.28)
    st(p, W("baring", 76.54) - 0.05, I.person(540, 455, 240, "lie"), NAVY, 6, dur=0.4)
    tx(p, W("baring", 76.54) + 0.36, 540, 525, "baring", 50, NAVY, dur=0.28)
    st(p, W("berpeluh", 77.2) - 0.0, I.drops(880, 400, 1.3), TEAL, 6, dur=0.35)
    tx(p, W("berpeluh", 77.2) + 0.36, 880, 525, "berpeluh", 50, NAVY, dur=0.35)
    st(p, W("lama-lama", 77.72) - 0.05, I.arrow_down(540, 640, 100), INK, 8, dur=0.25)
    tx(p, W("lama-lama", 77.72) + 0.25, 700, 640, "lama-lama...", 44, INK, "handr", dur=0.4)
    st(p, W("kotor", 78.58) - 0.15, I.smudge(200, 820, 0.9), "#8B5A2B", 6, dur=0.3, fill="#C89B6A")
    tx(p, W("kotor", 78.58) + 0.2, 200, 935, "kotor", 58, RED, dur=0.3)
    st(p, W("bau", 79.18) - 0.15, I.stink(540, 800, 1.0), "#6E8B2B", 7, dur=0.4)
    tx(p, W("bau", 79.18) + 0.3, 540, 935, "bau", 58, RED, dur=0.25)
    st(p, W("motor", 80.0) - 0.05, I.gear(880, 815, 72), INK, 7, dur=0.45)
    cross(p, W("motor", 80.0) + 0.45, 880, 815, 80)
    tx(p, W("pun", 80.48) + 0.15, 880, 935, "motor rosak", 50, RED, dur=0.45)
    p.add(Stamp(W("bermasalah", 80.96) + 0.05, 540, 1130, "BERMASALAH!", RED, 70, rot=-4))

    # ============ P7  Coway service package: cleaned every 12 months, 4 steps
    p = page(81.75)
    a = tx(p, W("pakej", 82.26) - 0.1, 540, 125, "PAKEJ SERVIS COWAY", 84, GREEN, "brush", dur=0.95)
    box(p, a.t1 + 0.02, a, GREEN, dur=0.3)
    tx(p, W("dibersihkan", 84.14) - 0.1, 400, 265, "dibersihkan setiap", 56, NAVY, dur=0.75)
    a = tx(p, W("12", 85.22) - 0.05, 400, 360, "12 BULAN", 92, GREEN, "brush", dur=0.45)
    st(p, W("kerusi", 83.3), I.calendar(860, 315, 0.95), GREEN, 7, dur=0.55)
    tx(p, W("setiap", 84.78), 860, 335, "12", 64, GREEN, "brush", dur=0.25)
    steps = [
        (W("buka", 86.06) - 0.1, 285, 610, "peel", "buka kulit", 0.45, 0.5),
        (W("vakum", 87.14) - 0.15, 795, 610, "vacuum", "vakum", 0.35, 0.3),
        (W("bersihkan", 87.94) - 0.1, 285, 980, "spray", "bersihkan", 0.4, 0.45),
        (W("sampai", 89.22) - 0.08, 795, 980, "uv", "sterilisasi UV", 0.45, 0.6),
    ]
    mk = {"peel": lambda x, y: I.peel(x, y, 0.8), "vacuum": lambda x, y: I.vacuum(x, y, 0.9),
          "spray": lambda x, y: I.spray(x, y, 0.85), "uv": lambda x, y: I.uv_lamp(x, y, 0.95)}
    for i, (t0, x, y, kind, lab, d_icon, d_lab) in enumerate(steps):
        st(p, t0, I.circle(x - 200, y - 110, 30), PURPLE, 5, dur=0.12, fill="#E6DAFF")
        tx(p, t0 + 0.1, x - 200, y - 108, str(i + 1), 44, PURPLE, "brush", dur=0.06)
        st(p, t0 + 0.14, mk[kind](x, y), PURPLE if kind == "uv" else TEAL, 6, dur=d_icon)
        tx(p, t0 + 0.14 + d_icon, x, y + 150, lab, 50, NAVY, dur=d_lab)
    tx(p, W("permukaan", 88.58), 285, 1180, "permukaan", 50, NAVY, dur=0.5)
    p.add(Sparkle(W("UV", 90.42) + 0.1, 795, 960, 150, "#B57BFF"))

    # ============ P8  no headache finding a technician; someone to call; not on your own
    p = page(90.95)
    a = tx(p, W("kau", 90.72) + 0.58, 540, 110, "TAK PERLU LAGI...", 92, NAVY, "brush", dur=0.45)
    a = tx(p, W("pening", 91.84) - 0.05, 575, 290, "pening cari tukang", 60, INK, dur=0.75)
    strike(p, a.t1 + 0.02, a)
    cross(p, a.t1 + 0.24, 120, 290, 50)
    a = tx(p, W("atau", 92.84) + 0.05, 575, 420, "fikir macam mana nak jaga", 54, INK, dur=1.0)
    strike(p, a.t1 + 0.02, a)
    cross(p, a.t1 + 0.24, 120, 420, 50)
    tx(p, W("kalau", 95.0), 540, 575, "kalau ada masalah?", 58, ORANGE, "brush", dur=0.85)
    st(p, W("ada", 96.18) - 0.05, I.phone(240, 800, 1.05), GREEN, 7, dur=0.55)
    tx(p, W("pihak", 96.82) - 0.05, 660, 760, "ada pihak boleh", 56, NAVY, dur=0.7)
    a = tx(p, W("hubungi", 97.86) - 0.12, 660, 855, "DIHUBUNGI", 86, GREEN, "brush", dur=0.4)
    check(p, a.t1 + 0.02, a.left + a.w + 50, 850, 52)
    st(p, W("tak", 98.28) - 0.1, I.person(220, 1290, 300, "happy"), INK, 7, dur=0.5)
    tx(p, W("tak", 98.28) + 0.42, 640, 1050, "tak payah terkial-kial", 54, NAVY, dur=0.6)
    tx(p, W("sendiri", 99.56) - 0.22, 640, 1130, "sendiri!", 62, PURPLE, "brush", dur=0.3)

    # ============ P9  comparison: Brand O vs Coway
    p = page(100.0)
    st(p, 100.28, line_path((540, 60), (540, 1300)), INK, 6, dur=0.28, wob=1.0)
    a = tx(p, 100.58, 270, 95, "BRAND O", 84, RED, "brush", dur=0.4)
    under(p, a.t1, a, RED, 0.2)
    p.add(Image(W("kau", 101.22) - 0.4, IMG_BRANDO, 270, 330, 210, rot=-3, tape=False))
    tx(p, W("beli", 101.48) - 0.05, 270, 535, "beli tunai", 56, NAVY, dur=0.45)
    tx(p, W("kerusi", 101.94), 270, 625, "terus milik kau", 54, GREEN, dur=0.95)
    check(p, W("kau", 103.24) + 0.05, 50, 620, 40)
    tx(p, W("itu", 103.44), 270, 712, "(itu kelebihan dia)", 40, INK, "handr", dur=0.9)
    tx(p, W("tapi", 104.7) - 0.05, 270, 840, "TAPI...", 66, RED, "brush", dur=0.35)
    tx(p, W("servis", 105.32) - 0.05, 270, 930, "servis &", 54, NAVY, dur=0.45)
    tx(p, W("penyelenggaraan", 105.98) - 0.05, 270, 1010, "penyelenggaraan", 50, NAVY, dur=0.7)
    a = tx(p, W("uruskan", 107.38) - 0.1, 270, 1120, "urus SENDIRI", 62, RED, "brush", dur=0.5)
    cross(p, a.t1 + 0.02, 270 + a.w / 2 + 40, 1118, 40)
    a = tx(p, W("coway", 108.87) - 0.05, 810, 95, "COWAY", 84, GREEN, "brush", dur=0.4)
    under(p, a.t1, a, GREEN, 0.2)
    p.add(Image(W("coway", 108.87) + 0.35, IMG_COWAY, 810, 330, 230, rot=3, tape=False, glow="#9CFFC9"))
    tx(p, W("bayar", 109.42) - 0.05, 810, 535, "bayar", 56, NAVY, dur=0.3)
    a = tx(p, W("ansur", 110.0) - 0.1, 810, 625, "ansur-ansur", 66, GREEN, "brush", dur=0.5)
    check(p, a.t1 + 0.03, 1020, 620, 40)
    tx(p, W("servis", 110.62) - 0.05, 810, 840, "servis pun", 56, NAVY, dur=0.55)
    tx(p, W("ada", 111.52) - 0.05, 810, 930, "ada orang", 56, NAVY, dur=0.35)
    a = tx(p, W("jagakan", 111.88) - 0.12, 810, 1030, "JAGAKAN!", 80, GREEN, "brush", dur=0.34)
    check(p, a.t1 + 0.02, 810, 1135, 56)

    # ============ P10 choose by your needs; your body deserves rest
    p = page(112.65)
    a = tx(p, W("pilih", 113.0), 540, 105, "PILIH IKUT KEPERLUAN", 82, PURPLE, "brush", dur=0.95)
    st(p, a.t1 + 0.02, I.scale(540, 430, 0.92), INK, 7, dur=0.45)
    tx(p, W("milik", 114.78) - 0.12, 300, 560, "milik terus", 56, RED, dur=0.55)
    tx(p, W("atau", 115.52), 540, 650, "atau", 44, INK, "handr", dur=0.22)
    tx(p, W("ringan", 116.08) - 0.15, 780, 560, "ringan &", 56, GREEN, dur=0.45)
    tx(p, W("senang", 116.68) - 0.05, 780, 640, "senang jaga", 56, GREEN, dur=0.55)
    tx(p, W("badan", 118.52) - 0.3, 540, 850, "apa-apa pun, badan kau", 56, NAVY, dur=0.95)
    a = tx(p, W("layak", 119.26) - 0.06, 540, 975, "LAYAK BEREHAT", 108, RED, "brush", dur=0.6)
    st(p, a.t1 + 0.03, I.heart(540, 1160, 70), RED, 7, dur=0.3, fill="#FF8FA8")
    p.add(Sparkle(a.t1 + 0.05, 540, 975, 330, "#FF5C8A", n=8))

    # ============ P11 CTA: interested? DM me now, package for your budget, FX Coway
    p = page(120.35)
    a = tx(p, W("berminat", 120.66), 540, 120, "BERMINAT?", 124, RED, "brush", dur=0.42)
    p.add(Sparkle(a.t1, 540, 120, 280, "#FF8A00"))
    st(p, W("DM", 121.08) - 0.2, I.chat(520, 380, 700, 230), NAVY, 8, dur=0.4, fill="#FFFFFF")
    tx(p, W("DM", 121.08) + 0.2, 400, 340, "DM saya", 76, NAVY, dur=0.4)
    tx(p, W("sekarang", 121.86) - 0.05, 610, 430, "SEKARANG!", 84, GREEN, "brush", dur=0.4)
    st(p, W("saya", 122.44), I.plane(950, 250, 0.7), ORANGE, 6, dur=0.35)
    tx(p, W("terangkan", 122.74) - 0.05, 540, 640, "saya terangkan pakej", 56, NAVY, dur=0.9)
    a = tx(p, W("sesuai", 123.78) - 0.05, 540, 735, "ikut BAJET KAU", 86, ORANGE, "brush", dur=0.9)
    hilite(p, a.t1 + 0.02, a, "y")
    p.add(Image(W("saya", 125.04) - 0.5, IMG_COWAY, 790, 1040, 300, rot=4, glow="#FFFFFF"))
    tx(p, W("saya", 125.04) - 0.02, 300, 930, "saya,", 50, INK, "handr", dur=0.3)
    a = tx(p, W("FX", 125.74) - 0.08, 300, 1030, "FX Coway", 104, NAVY, "brush", dur=0.8)
    st(p, a.t1 + 0.02, underline_path(a.left - 10, a.left + a.w + 20, 1100, 18), RED, 9, dur=0.3)
    p.add(Sparkle(a.t1 + 0.1, 300, 1030, 230, "#FFB000"))

    schedule()


def schedule():
    """One hand, one pen: an element that starts while the previous is still being drawn trims the
    previous one (it keeps its own start, which is on its word). Then each page's camera pan is fitted
    into the gap between the last stroke of the page before and the first element of this page."""
    pens = sorted((e for pg in PAGES for e in pg.els if e.pen), key=lambda e: e.t0)
    for a, b in zip(pens, pens[1:]):
        if b.t0 < a.t1 - 0.01:
            a.dur = max(0.12, b.t0 - a.t0 - 0.01)
        if b.t0 < a.t1 - 0.01:
            b.t0 = a.t1 + 0.01
    for i, pg in enumerate(PAGES):
        pg.t_in = min(e.t0 for e in pg.els) if i else 0.0
        if i:
            prev_end = max(e.t1 for e in PAGES[i - 1].els if e.pen)
            gap = pg.t_in - prev_end
            pg.move = max(0.38, min(0.85, gap - 0.02))
            if gap < 0.38:
                print(f"warning: page {i} pan squeezed ({gap:.2f}s)")
        else:
            pg.move = 0.0
    for i, pg in enumerate(PAGES):
        pg.t_out = PAGES[i + 1].t_in - PAGES[i + 1].move if i + 1 < len(PAGES) else DUR


build()


def sound_events():
    ev = []
    for pg in PAGES:
        for e in pg.els:
            ev.extend(e.sounds())
        if pg.idx > 0:
            ev.append((pg.t_in - pg.move * 0.95, "whoosh", None))
    ev.append((OVERVIEW_T - 0.1, "whoosh_big", None))
    ev.append((OVERVIEW_T + 0.6, "sparkle", None))
    return sorted(ev, key=lambda e: e[0])
