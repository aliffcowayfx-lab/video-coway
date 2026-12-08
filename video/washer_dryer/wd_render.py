#!/usr/bin/env python3
"""Render the Coway washer-dryer story video ("Baju Sekolah Tak Kering"), 1080x1920, 30 fps,
synced to the voiceover's word timings. Drawing helpers are shared with video/render.py.

    python3 video/washer_dryer/wd_render.py                      # full render -> output/_wd_video_only.mp4
    python3 video/washer_dryer/wd_render.py --still 33.5 a.png   # one frame, for checking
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
sys.path.insert(0, os.path.dirname(HERE))
import render as B  # noqa: E402  (shared primitives from the first video)
from render import (CX, FPS, GOLD, H, INK, PINK, RED, SKIN, TEAL, W, WHITE, YELLOW, P, check_path, clamp,  # noqa: E402
                    col, confetti, decay, eio, eo, heart_path, hx, icon_person, mix, partial, pop, prog, rays,
                    rrect, soft_circle, sparkle, text, tw)

REPO = B.REPO
VOICE = os.path.join(REPO, "assets", "washer-dryer", "voiceover.mp3")
DUR = 80.0
NFRAMES = int(round(DUR * FPS))
SKY, BLUE, ORANGE, GREEN = "#8FD3FF", "#3E7BFA", "#FF8A3D", "#7BD88F"

# ------------------------------------------------------------------ assets
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
_wm = np.asarray(Image.open(os.path.join(HERE, "washer_cutout.png")).convert("RGBA")).copy()
WASHER = skia.Image.fromarray(_wm, colorType=skia.kRGBA_8888_ColorType)
_grey = _wm.copy()
_grey[..., :3] = np.clip(_grey[..., :3].astype(np.float32) * 0.45, 0, 255).astype(np.uint8)
WASHER_DIM = skia.Image.fromarray(_grey, colorType=skia.kRGBA_8888_ColorType)
# door glass, as fractions of the cutout (centre x, centre y, radius / width)
DOOR = (0.495, 0.459, 0.30)


def load_env():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", VOICE, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop = 16000 // FPS
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(a) else 0
                    for i in range(NFRAMES)])
    rms = rms / (np.percentile(rms[rms > 0], 95) + 1e-9)
    out = np.zeros(NFRAMES)
    v = 0.0
    for i, x in enumerate(np.clip(rms, 0, 1.2)):
        v = x if x > v else v * 0.82 + x * 0.18
        out[i] = v
    return np.clip(out, 0, 1)


ENV = load_env()


def env(t):
    return float(ENV[min(NFRAMES - 1, max(0, int(t * FPS)))])


# captions: reuse the first video's caption renderer with these words
WORDS = json.load(open(os.path.join(HERE, "wd_captions.json")))
B.CHUNKS = B.build_chunks(WORDS)
B.CAPTION_END = 71.5  # from here the CTA graphics carry the words

# ------------------------------------------------------------------ props
CLOTH_COLS = ["#FFFFFF", "#3E7BFA", "#FF6B8B", "#FFD23F", "#19D3C5", "#B48CFF"]


def draw_washer(c, x, y, h, alpha=1.0, glow=None, glow_a=0.6, dim=False, spin=None, heat=0.0, rot=0.0):
    """(x, y) is the centre. spin: time value to tumble clothes inside the drum."""
    if alpha <= 0.004 or h <= 1:
        return
    s = h / WASHER.height()
    w = WASHER.width() * s
    if glow:
        soft_circle(c, x, y, h * 0.78, glow, glow_a * alpha)
    c.drawOval(skia.Rect.MakeXYWH(x - w * 0.5, y + h * 0.46, w, h * 0.08), P("#000000", 0.5 * alpha, blur=18))
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(alpha)
    c.drawImageRect(WASHER_DIM if dim else WASHER, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), SAMP, p)
    dx, dy, dr = -w / 2 + DOOR[0] * w, -h / 2 + DOOR[1] * h, DOOR[2] * w * 0.86
    if spin is not None and not dim:
        c.save()
        c.clipPath(skia.Path().addCircle(dx, dy, dr), doAntiAlias=True)
        for i in range(7):
            ang = spin * 3.2 + i * 0.9
            rr = dr * (0.35 + 0.12 * (i % 3))
            cx_, cy_ = dx + math.cos(ang) * rr, dy + math.sin(ang) * rr + dr * 0.25
            c.save()
            c.translate(cx_, cy_)
            c.rotate(math.degrees(ang) + i * 40)
            rrect(c, -dr * 0.22, -dr * 0.11, dr * 0.44, dr * 0.22, dr * 0.1,
                  P(CLOTH_COLS[i % len(CLOTH_COLS)], 0.75 * alpha))
            c.restore()
        if heat > 0:
            c.drawCircle(dx, dy, dr, P(ORANGE, 0.35 * heat * alpha))
        c.restore()
        hl = skia.Path().addArc(skia.Rect.MakeXYWH(dx - dr * 0.8, dy - dr * 0.8, dr * 1.6, dr * 1.6), 200, 70)
        c.drawPath(hl, P(WHITE, 0.35 * alpha, stroke=dr * 0.06))
    if heat > 0:
        soft_circle(c, dx, dy, dr * 1.3, ORANGE, 0.45 * heat * alpha)
    c.restore()


def door_point(x, y, h):
    s = h / WASHER.height()
    w = WASHER.width() * s
    return x - w / 2 + DOOR[0] * w, y - h / 2 + DOOR[1] * h


def phone(c, x, y, s, alpha=1.0, screen="#F2F5F7"):
    """Phone frame centred at (x, y); content is drawn in a 480x900 screen around the origin."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rrect(c, -270, -495, 540, 1000, 70, P("#000000", 0.45 * alpha, blur=24))
    rrect(c, -270, -510, 540, 1000, 70, P("#1B1F24", alpha))
    rrect(c, -245, -485, 490, 950, 50, P(screen, alpha))
    rrect(c, -70, -485, 140, 34, 17, P("#1B1F24", alpha))


def phone_end(c):
    c.restore()


def bubble(c, x, y, w, lines, size, t0, t, left=True, colr=WHITE, fg=INK):
    """Chat bubble whose top-left (or top-right) corner is at (x, y). Returns its height."""
    if t < t0:
        return 0
    k = pop(t, t0, 0.35)
    lh = size * 1.3
    h = 34 + lh * len(lines)
    ox = x if left else x - w
    c.save()
    c.translate(ox + (0 if left else w), y)
    c.scale(k, k)
    c.translate(-(ox + (0 if left else w)), -y)
    rrect(c, ox, y + 4, w, h, 30, P("#000000", 0.18, blur=8))
    rrect(c, ox, y, w, h, 30, P(colr))
    for i, ln in enumerate(lines):
        text(c, ln, ox + 26, y + 17 + lh * (i + 0.5), size, fg, "bold", align="l")
    c.restore()
    return h


def typing(c, x, y, t, a=1.0):
    rrect(c, x, y, 150, 70, 35, P(WHITE, a))
    for i in range(3):
        b = 0.5 + 0.5 * math.sin(t * 9 - i * 0.9)
        c.drawCircle(x + 40 + i * 35, y + 35 - 8 * b, 11, P("#9AA7AE", a))


def mom(c, x, y, s, alpha=1.0, scarf=PINK, body="#7B5CD6", phone_glow=0.0, arm_up=0.0):
    """Mother in a tudung and baju kurung; (x, y) is the ground point, ~400*s tall."""
    if alpha <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    if alpha < 0.999:
        c.saveLayerAlpha(None, int(alpha * 255))
    dress = skia.Path().moveTo(-55, -300).lineTo(55, -300).lineTo(95, 0).lineTo(-95, 0).close()
    c.drawPath(dress, P(body))
    c.drawLine(-48, -270, -60, -160, P(body, stroke=26))
    if arm_up > 0:
        c.drawLine(48, -270, 48 + 30 * arm_up, -270 - 20 * arm_up, P(body, stroke=26))
        c.drawLine(48 + 30 * arm_up, -270 - 20 * arm_up, 30, -330 * (0.85 + 0.15 * (1 - arm_up)),
                   P(body, stroke=24))
        px, py = 22, -350
        if phone_glow > 0:
            c.drawCircle(px, py, 70, P(SKY, 0.5 * phone_glow, blur=30))
        rrect(c, px - 20, py - 34, 40, 68, 8, P("#1B1F24"))
        rrect(c, px - 15, py - 28, 30, 56, 5, P(SKY, 0.4 + 0.6 * phone_glow))
    else:
        c.drawLine(48, -270, 60, -160, P(body, stroke=26))
    drape = skia.Path().moveTo(-62, -350).quadTo(-80, -270, -40, -250).lineTo(40, -250).quadTo(80, -270, 62, -350).close()
    c.drawPath(drape, P(scarf))
    c.drawCircle(0, -362, 60, P(scarf))
    c.drawOval(skia.Rect.MakeXYWH(-36, -392, 72, 82), P(SKIN))
    c.drawCircle(-14, -352, 5, P(INK))
    c.drawCircle(14, -352, 5, P(INK))
    c.drawPath(skia.Path().moveTo(-12, -330).quadTo(0, -324, 12, -330), P("#7A3B2E", stroke=4))
    if alpha < 0.999:
        c.restore()
    c.restore()


def mom_face(c, cx, cy, r, closed=1.0, smile=1.0, scarf=PINK):
    c.drawCircle(cx, cy + r * 0.08, r * 1.25, P("#000000", 0.35, blur=r * 0.12))
    drape = skia.Path().moveTo(cx - r * 1.2, cy).quadTo(cx - r * 1.4, cy + r * 1.3, cx - r * 0.6, cy + r * 1.45) \
        .lineTo(cx + r * 0.6, cy + r * 1.45).quadTo(cx + r * 1.4, cy + r * 1.3, cx + r * 1.2, cy).close()
    c.drawPath(drape, P(scarf))
    c.drawCircle(cx, cy, r * 1.22, P(scarf))
    c.drawOval(skia.Rect.MakeXYWH(cx - r * 0.82, cy - r * 0.78, r * 1.64, r * 1.84), P(SKIN))
    ey = cy + r * 0.05
    for sg in (-1, 1):
        ex = cx + sg * r * 0.34
        if closed < 0.5:
            c.drawCircle(ex, ey, r * 0.08, P("#2A1A12"))
        else:
            arc = skia.Path().addArc(skia.Rect.MakeXYWH(ex - r * 0.15, ey - r * 0.1, r * 0.3, r * 0.16), 15, 150)
            c.drawPath(arc, P("#2A1A12", stroke=r * 0.05))
        c.drawOval(skia.Rect.MakeXYWH(ex + sg * r * 0.08 - r * 0.14, cy + r * 0.32, r * 0.28, r * 0.14),
                   P(PINK, 0.45 * smile, blur=r * 0.04))
    my = cy + r * 0.55
    mw = r * (0.2 + 0.1 * smile)
    m = skia.Path().moveTo(cx - mw, my).quadTo(cx, my + smile * r * 0.24, cx + mw, my)
    c.drawPath(m, P("#7A3B2E", stroke=r * 0.05))


def kid(c, x, y, s, alpha=1.0, bag=True):
    """School kid: white shirt, navy trousers, school bag; (x, y) ground point."""
    if alpha <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    if bag:
        rrect(c, -78, -290, 60, 120, 16, P(RED))
    for sg in (-1, 1):
        c.drawLine(sg * 16, -150, sg * 20, -10, P("#1E2A5A", stroke=32))
    for sg in (-1, 1):
        c.drawLine(sg * 46, -270, sg * 62, -170, P(WHITE, stroke=26))
    rrect(c, -50, -300, 100, 160, 40, P(WHITE))
    c.drawPath(skia.Path().moveTo(-20, -300).lineTo(0, -270).lineTo(20, -300), P("#C9D3D8", stroke=6))
    rrect(c, -50, -170, 100, 30, 8, P("#1E2A5A"))
    if bag:
        c.drawLine(-36, -298, -36, -200, P("#B3202B", stroke=10))
    c.drawCircle(0, -350, 46, P(SKIN))
    hp = skia.Path().addArc(skia.Rect.MakeXYWH(-48, -400, 96, 92), 180, 180)
    c.drawPath(hp, P("#1A1A1A"))
    for sg in (-1, 1):
        c.drawCircle(sg * 15, -348, 5, P(INK))
    c.drawPath(skia.Path().moveTo(-14, -328).quadTo(0, -316, 14, -328), P("#7A3B2E", stroke=4))
    c.restore()


def shirt_path(s):
    p = skia.Path()
    pts = [(-60, -170), (-150, -140), (-235, -55), (-180, 5), (-140, -35), (-140, 170), (140, 170), (140, -35),
           (180, 5), (235, -55), (150, -140), (60, -170)]
    for i, (x, y) in enumerate(pts):
        p.moveTo(x * s, y * s) if i == 0 else p.lineTo(x * s, y * s)
    p.quadTo(0, -110 * s, -60 * s, -170 * s)
    p.close()
    return p


def shirt(c, x, y, s, colr=WHITE, alpha=1.0, rot=0.0, wet=0.0, t=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.drawPath(shirt_path(s), P("#000000", 0.25 * alpha, blur=10 * s + 1))
    c.drawPath(shirt_path(s), P(colr, alpha))
    c.drawPath(skia.Path().moveTo(-60 * s, -170 * s).lineTo(-10 * s, -100 * s).lineTo(0, -125 * s)
               .lineTo(10 * s, -100 * s).lineTo(60 * s, -170 * s), P("#C9D3D8", alpha, stroke=7 * s))
    for k in range(3):
        c.drawCircle(0, (-60 + k * 70) * s, 8 * s, P("#C9D3D8", alpha))
    if wet > 0:
        for i, (wx, wy) in enumerate(((-70, -20), (60, 40), (-20, 100), (90, -60))):
            c.drawOval(skia.Rect.MakeXYWH((wx - 30) * s, (wy - 20) * s, 60 * s, 40 * s), P("#9FB9C8", 0.6 * wet * alpha))
        for i in range(5):
            ph = (t * 1.3 + i / 5) % 1
            dxp = (-110 + i * 55) * s
            dyp = (175 + ph * 160) * s
            drop(c, dxp, dyp, 9 * s, SKY, wet * alpha * (1 - ph))
    c.restore()


def drop(c, x, y, r, colr, a):
    if a <= 0.01:
        return
    p = skia.Path().moveTo(x, y - r * 2.2)
    p.quadTo(x + r * 1.1, y - r * 0.2, x, y + r)
    p.quadTo(x - r * 1.1, y - r * 0.2, x, y - r * 2.2)
    c.drawPath(p, P(colr, a))


def iron(c, x, y, s):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    body = skia.Path().moveTo(-130, 40).lineTo(140, 40).quadTo(150, -40, 30, -70).lineTo(-130, -70).close()
    c.drawPath(body, P("#000000", 0.3, blur=10))
    c.drawPath(body, P(TEAL))
    c.drawRect(skia.Rect.MakeXYWH(-130, 22, 270, 18), P("#C9D3D8"))
    c.drawPath(skia.Path().moveTo(-90, -70).quadTo(-80, -150, 20, -140).quadTo(60, -130, 50, -70),
               P("#0E6E72", stroke=26))
    c.restore()


def cloud(c, x, y, s, colr="#9AA9B8", a=1.0):
    for dx, dy, r in ((-110, 20, 85), (-20, -30, 115), (95, 10, 90), (0, 45, 95), (170, 50, 60), (-180, 55, 55)):
        c.drawCircle(x + dx * s, y + dy * s, r * s, P(colr, a))


def sun(c, x, y, r, a=1.0, t=0.0):
    rays(c, x, y, 12, r * 2.2, t * 30, YELLOW, 0.5 * a)
    c.drawCircle(x, y, r * 1.3, P(YELLOW, 0.3 * a, blur=r * 0.4))
    c.drawCircle(x, y, r, P(YELLOW, a))


def moon(c, x, y, r, a=1.0):
    m = skia.Op(skia.Path().addCircle(x, y, r), skia.Path().addCircle(x + r * 0.5, y - r * 0.35, r * 0.9),
                skia.kDifference_PathOp)
    c.drawCircle(x, y, r * 1.6, P("#FFF3C4", 0.18 * a, blur=r * 0.5))
    c.drawPath(m, P("#FFF3C4", a))


def stars(c, t, a, seed=11, n=22, y0=200, y1=1150):
    if a <= 0.01:
        return
    rng = np.random.default_rng(seed)
    for i in range(n):
        sx, sy = rng.uniform(80, 1000), rng.uniform(y0, y1)
        tw_ = 0.5 + 0.5 * math.sin(t * 3 + i * 1.7)
        sparkle(c, sx, sy, rng.uniform(5, 13), WHITE, a * (0.3 + 0.6 * tw_))


def clothesline(c, x, y, s, t, a=1.0):
    pole = P("#C9D3D8", a, stroke=14 * s)
    c.drawLine(x - 260 * s, y - 170 * s, x - 260 * s, y + 170 * s, pole)
    c.drawLine(x + 260 * s, y - 170 * s, x + 260 * s, y + 170 * s, pole)
    rope = skia.Path().moveTo(x - 260 * s, y - 150 * s).quadTo(x, y - 100 * s, x + 260 * s, y - 150 * s)
    c.drawPath(rope, P(WHITE, a, stroke=5 * s))
    for i, cc in enumerate((WHITE, BLUE, PINK)):
        sx = x + (-150 + i * 150) * s
        c.save()
        c.translate(sx, y - 40 * s)
        c.rotate(math.sin(t * 2 + i) * 4)
        c.drawPath(shirt_path(0.42 * s), P(cc, a))
        c.restore()


def red_x(c, x, y, r, f, a=1.0):
    for k, (sx, sy, ex, ey) in enumerate(((-1, -1, 1, 1), (1, -1, -1, 1))):
        ff = clamp(f * 2 - k)
        if ff <= 0:
            continue
        ff = eo(ff)
        c.drawLine(x + sx * r, y + sy * r, x + sx * r + (ex - sx) * r * ff, y + sy * r + (ey - sy) * r * ff,
                   P(RED, a, stroke=r * 0.2))


def cal(c, x, y, s, header, label, flip=0.0, hcol=RED):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rrect(c, -170, -150, 340, 330, 36, P("#000000", 0.4, blur=14))
    rrect(c, -170, -160, 340, 330, 36, P(WHITE))
    c.save()
    c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-170, -160, 340, 330), 36, 36))
    c.drawRect(skia.Rect.MakeXYWH(-170, -160, 340, 90), P(hcol))
    c.restore()
    for sg in (-1, 1):
        rrect(c, sg * 85 - 12, -190, 24, 70, 12, P("#3A3A3A"))
    text(c, header, 0, -115, 44, WHITE, "black")
    c.save()
    c.translate(0, 50)
    c.scale(1, max(0.05, abs(math.cos(flip * math.pi))))
    text(c, label, 0, 0, 150 if len(label) < 4 else 96, INK, "anton")
    c.restore()
    c.restore()


def pill(c, x, y, w, h, label, size, bg, fg, s=1.0, fnt="anton"):
    if s <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rrect(c, -w / 2, -h / 2 + 6, w, h, h / 2, P("#000000", 0.35, blur=10))
    rrect(c, -w / 2, -h / 2, w, h, h / 2, P(bg))
    text(c, label, 0, 0, size, fg, fnt)
    c.restore()


def kg_badge(c, x, y, s, num, label, colr, t, t0):
    if s <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rays(c, 0, 0, 14, 380, t * 40, colr, 0.35)
    c.drawCircle(0, 8, 190, P("#000000", 0.4, blur=20))
    c.drawCircle(0, 0, 190, P(colr))
    c.drawCircle(0, 0, 172, P(WHITE, 0.8, stroke=6))
    text(c, label, 0, -100, 50, INK, "black")
    text(c, num, -28, 20, 200, INK, "anton")
    text(c, "KG", 98, 56, 70, INK, "anton")
    c.restore()


# ------------------------------------------------------------------ rain
_rr = np.random.default_rng(21)
RAIN = [(_rr.uniform(-200, W + 200), _rr.uniform(0, H), _rr.uniform(900, 1500), _rr.uniform(30, 70),
         _rr.uniform(0.15, 0.45)) for _ in range(150)]
RAIN_ON = [(10.45, 33.0), (65.6, 70.5)]


def rain_amount(t):
    a = 0.0
    for t0, t1 in RAIN_ON:
        a = max(a, eo(prog(t, t0, 0.6)) * (1 - eo(prog(t, t1, 0.8))))
    return a


def draw_rain(c, t):
    a = rain_amount(t)
    if a <= 0.01:
        return
    for x, y, sp, ln, al in RAIN:
        yy = (y + t * sp) % (H + 200) - 100
        xx = x - (yy * 0.18)
        c.drawLine(xx, yy, xx - ln * 0.18, yy - ln, P("#BFD8EA", al * a, stroke=3))


# ------------------------------------------------------------------ background
PALETTE = [  # time, top, bottom, glow
    (0.0, "#063440", "#01121A", "#19D3C5"),
    (2.0, "#151B3A", "#04050E", "#7FA7FF"),
    (9.4, "#1A2836", "#060A10", "#7FA7FF"),
    (15.0, "#2B2440", "#0B0812", "#FFB547"),
    (17.4, "#101736", "#03040C", "#6F8BFF"),
    (21.7, "#1D2733", "#070A0E", "#8FA9C0"),
    (31.1, "#04424A", "#011218", "#19D3C5"),
    (40.9, "#3E2410", "#120803", "#FFB547"),
    (48.1, "#0D3B5A", "#03121C", "#FFD23F"),
    (54.2, "#101736", "#03040C", "#BFD0FF"),
    (57.9, "#341226", "#0E040A", "#FF7A9A"),
    (65.6, "#1D2733", "#070A0E", "#8FA9C0"),
    (70.4, "#04424A", "#011218", "#19D3C5"),
]


def palette(t):
    cur = [hx(x) for x in PALETTE[0][1:]]
    for k in PALETTE[1:]:
        if t >= k[0]:
            f = eio(prog(t, k[0], 0.7))
            cur = [mix(cur[i], k[1 + i], f) for i in range(3)]
    return cur


def draw_bg(c, t):
    top, bot, glow = palette(t)
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    e = env(t)
    soft_circle(c, CX, 760, 760 + 140 * e, glow, 0.22 + 0.28 * e)
    for x, y, r, a, sp, ph in B.PARTS:
        yy = (y - t * sp) % (H + 100) - 50
        xx = x + math.sin(t * 0.5 + ph) * 30
        soft_circle(c, xx, yy, r * (1 + 0.4 * e), glow, a * (0.7 + 0.6 * e))


FLASHES = [0.7, 2.04, 33.04, 35.44, 43.38, 60.42, 70.52, 71.6]
IMPACTS = [(0.7, 26), (5.2, 16), (33.04, 30), (35.44, 22), (43.38, 22), (60.42, 18), (70.52, 26)]


def draw_overlay(c, t, frame):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.45), H * 0.72,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.62)],
                                               [0, 0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    g = skia.Paint()
    g.setAlphaf(0.07)
    g.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(B.GRAIN[frame % len(B.GRAIN)], skia.Rect.MakeWH(W, H), skia.SamplingOptions(), g)
    for tf in FLASHES:
        a = 0.5 * decay(t, tf, 14) if t >= tf else 0
        if a > 0.01:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, a))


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


def title(c, s, y, size, colr, t0, t, glow=None, alpha=1.0, stroke=None, rot=0.0):
    text(c, s, CX, y, size, colr, "anton", stroke=stroke or max(8, size * 0.09), shadow=1, scale=pop(t, t0, 0.38),
         glow=glow, alpha=alpha, rot=rot)


# ------------------------------------------------------------------ scenes
def s_hook(c, t):  # 0 - 2.0  "Saya jual washer dryer."
    e = env(t)
    rays(c, CX, 780, 18, 1300, t * 25, TEAL, 0.22 * eo(prog(t, 0, 0.3)))
    if t >= 0.7:
        c.drawCircle(CX, 780, 120 + eo(prog(t, 0.7, 0.7)) * 900, P(YELLOW, 0.8 * (1 - prog(t, 0.7, 0.7)), stroke=18))
    sc = pop(t, 0.0, 0.5) * (1 + 0.07 * decay(t, 0.7, 6))
    draw_washer(c, CX, 800, 820 * sc, glow=TEAL, glow_a=0.55 + 0.3 * e, spin=t)
    text(c, "SAYA JUAL", CX, 210, 70, WHITE, "black", stroke=12, shadow=1, scale=pop(t, 0.0, 0.35))
    title(c, "WASHER DRYER", 330, 150, YELLOW, 0.7, t, glow=GOLD)


def s_mesej(c, t):  # 2.0 - 6.3  "tapi minggu ini ada satu mesej yang buat saya terdiam."
    title(c, "TAPI...", 240, 150, WHITE, 2.04, t, alpha=1 - prog(t, 4.0, 0.2))
    title(c, "SATU MESEJ...", 240, 130, YELLOW, 4.16, t, glow=GOLD, alpha=1 - prog(t, 5.15, 0.15))
    ps = pop(t, 2.2, 0.5)
    if ps <= 0:
        return
    shake = math.sin(t * 70) * 10 * decay(t, 4.16, 5)
    phone(c, CX + shake, 820, 0.85 * ps, screen="#0F1A24")
    text(c, "11:04", 0, -300, 150, WHITE, "anton")
    text(c, "malam", 0, -190, 34, "#9FB2C0", "bold")
    if t >= 4.16:
        k = eo(prog(t, 4.16, 0.35))
        y = -100 + (1 - k) * -120
        rrect(c, -220, y, 440, 150, 30, P(WHITE, 0.95 * k))
        c.drawCircle(-160, y + 75, 40, P("#25D366", k))
        mom_face(c, -160, y + 72, 22, closed=0, smile=0.4)
        text(c, "Pelanggan", -100, y + 48, 34, INK, "black", align="l", alpha=k)
        text(c, "1 mesej baru", -100, y + 100, 30, "#5A6A72", "bold", align="l", alpha=k)
    phone_end(c)
    if t >= 5.2:
        s = pop(t, 5.2, 0.3)
        c.save()
        c.translate(CX, 1210)
        c.rotate(-5)
        c.scale(s, s)
        rrect(c, -260, -70, 520, 140, 24, P(RED))
        text(c, "TERDIAM", 0, 0, 100, WHITE, "anton")
        c.restore()


def s_malam(c, t):  # 6.3 - 9.4  "Pukul 11 malam, seorang ibu mesej saya."
    moon(c, 880, 300, 70, eo(prog(t, 6.3, 0.5)))
    stars(c, t, eo(prog(t, 6.3, 0.5)), y1=700)
    s = pop(t, 6.4, 0.45)
    if s > 0:
        c.save()
        c.translate(CX, 560)
        c.scale(s, s)
        rrect(c, -330, -130, 660, 260, 40, P("#000000", 0.5, blur=16))
        rrect(c, -330, -140, 660, 260, 40, P("#0A0F14"))
        rrect(c, -330, -140, 660, 260, 40, P("#FF3355", 0.6, stroke=6))
        blink = 1 if (t * 2) % 1 < 0.6 else 0.25
        text(c, "11", -150, -10, 190, "#FF4D5A", "anton", glow="#FF0022")
        text(c, ":", -20, -20, 170, "#FF4D5A", "anton", alpha=blink)
        text(c, "04", 120, -10, 190, "#FF4D5A", "anton", glow="#FF0022")
        text(c, "PM", 265, 60, 44, "#FF4D5A", "black")
        c.restore()
    title(c, "PUKUL 11 MALAM", 250, 110, WHITE, 6.58, t)
    if t >= 7.66:
        k = eo(prog(t, 7.66, 0.5))
        mom(c, CX, 1240 + (1 - k) * 60, 1.25, alpha=k, arm_up=eo(prog(t, 8.2, 0.35)),
            phone_glow=0.6 + 0.4 * math.sin(t * 6) if t >= 8.36 else 0)
        ts = pop(t, 7.96, 0.35)
        if ts > 0:
            c.save()
            c.translate(CX + 260, 850)
            c.scale(ts, ts)
            rrect(c, -100, -50, 200, 100, 50, P(PINK))
            text(c, "IBU", 0, 0, 64, WHITE, "anton")
            c.restore()


def s_chat(c, t):  # 9.4 - 15.0  "Dia tulis, hujan dah tiga hari, baju sekolah anak saya tak kering lagi."
    ps = pop(t, 9.45, 0.45)
    if ps <= 0:
        return
    phone(c, CX, 760, 1.05 * ps)
    rrect(c, -245, -485, 490, 130, 0, P("#075E54"))
    c.drawCircle(-180, -410, 38, P(WHITE))
    mom_face(c, -180, -414, 22, closed=0, smile=0.4)
    text(c, "Pelanggan", -125, -425, 36, WHITE, "black", align="l")
    text(c, "online", -125, -385, 26, "#BFE9E5", "bold", align="l")
    y = -300
    if 9.8 <= t < 10.6:
        typing(c, -215, y, t)
    h = bubble(c, -215, y, 420, ["Hujan dah 3 hari..."], 36, 10.6, t)
    if t >= 11.2:
        s = pop(t, 11.2, 0.3)
        text(c, "3 HARI", 140, y + 150, 64, BLUE, "anton", scale=s)
        for i in range(3):
            cloud(c, -175 + i * 85, y + 150, 0.17 * pop(t, 11.2 + i * 0.12, 0.3), "#9AA9B8")
    y += max(h, 0) + 140
    if 12.2 <= t < 12.56:
        typing(c, -215, y, t)
    bubble(c, -215, y, 440, ["Baju sekolah anak", "saya tak kering", "lagi..."], 36, 12.56, t)
    phone_end(c)
    if t >= 13.54:
        s = pop(t, 13.54, 0.35)
        c.save()
        c.translate(CX, 1240)
        c.rotate(-4)
        c.scale(s, s)
        rrect(c, -330, -70, 660, 140, 24, P(RED))
        text(c, "TAK KERING!", 0, 0, 100, WHITE, "anton")
        c.restore()


def s_esok(c, t):  # 15.0 - 17.4  "Esok pagi anak dia nak pergi sekolah."
    s = pop(t, 15.1, 0.45)
    ring = math.sin(t * 50) * 7 * (1 if 15.2 < t < 16.3 else 0)
    if s > 0:
        c.save()
        c.translate(330, 640)
        c.rotate(ring)
        c.scale(s, s)
        for sg in (-1, 1):
            c.drawCircle(sg * 120, -150, 50, P(RED))
        B.clock(c, 0, 0, 190, t, 0.05 + 0.25 * eo(prog(t, 15.2, 1.0)))
        c.restore()
        if 15.2 < t < 16.3:
            for sg in (-1, 1):
                for k in range(2):
                    c.drawLine(330 + sg * (240 + k * 40), 470 - k * 30, 330 + sg * (280 + k * 40), 430 - k * 30,
                               P(YELLOW, stroke=10))
    title(c, "ESOK PAGI", 230, 140, YELLOW, 15.18, t, glow=GOLD)
    if t >= 15.82:
        k = eo(prog(t, 15.82, 0.5))
        kid(c, 780 + (1 - k) * 200, 1180, 1.5, alpha=k)
    if t >= 16.4:
        pill(c, 780, 600, 380, 100, "NAK SEKOLAH", 58, WHITE, INK, pop(t, 16.4, 0.35))


def s_gosok(c, t):  # 17.4 - 21.7  "Malam itu, dia gosok baju yang lembap dengan harapan cepat kering."
    moon(c, 900, 250, 55, eo(prog(t, 17.4, 0.4)))
    title(c, "MALAM ITU", 250, 120, "#BFD0FF", 17.5, t, alpha=1 - prog(t, 18.6, 0.2))
    title(c, "GOSOK BAJU LEMBAP", 250, 110, WHITE, 18.68, t, alpha=1 - prog(t, 20.4, 0.2))
    title(c, "HARAP CEPAT KERING", 250, 110, YELLOW, 20.44, t, glow=GOLD)
    ss = pop(t, 17.6, 0.45)
    if ss <= 0:
        return
    rrect(c, 90, 1040, 900, 40, 20, P("#8C6E5A", ss))
    c.save()
    c.translate(CX, 760)
    c.scale(ss, ss)
    c.translate(-CX, -760)
    shirt(c, CX, 760, 1.35, WHITE, wet=1 - 0.5 * eo(prog(t, 21.0, 0.6)), t=t)
    c.restore()
    if t >= 18.5:
        k = eo(prog(t, 18.5, 0.4))
        sweep = math.sin((t - 18.6) * 4.2) if t >= 18.6 else 0
        ix, iy = CX + 170 * sweep, 760 + 40 * math.cos((t - 18.6) * 4.2) - (1 - k) * 400
        iron(c, ix, iy, 1.1)
        for i in range(6):
            ph = (t * 0.9 + i / 6) % 1
            soft_circle(c, ix - 80 + i * 35, iy - 120 - ph * 260, 40 + ph * 50, WHITE, 0.4 * (1 - ph) * k)
    if t >= 19.62:
        pill(c, 270, 1140, 300, 90, "LEMBAP", 54, SKY, INK, pop(t, 19.62, 0.3))


def s_kondo(c, t):  # 21.7 - 27.9  "Rumah dia kondo, tiada ampaian. Baju sidai dalam rumah sampai berbau."
    out = eio(prog(t, 24.7, 0.4))
    if out < 1:
        c.saveLayerAlpha(None, int((1 - out) * 255))
        rise = eo(prog(t, 21.8, 0.7))
        for bx, bw, bh, seed in ((250, 260, 900, 1), (CX + 120, 340, 1150, 2), (900, 240, 760, 3)):
            top = 1250 - bh * rise
            rrect(c, bx - bw / 2, top, bw, bh, 10, P("#2C3A4A"))
            rng = np.random.default_rng(seed)
            for r in range(int(bh / 70)):
                for cc in range(3):
                    lit = rng.uniform() < 0.35
                    c.drawRect(skia.Rect.MakeXYWH(bx - bw / 2 + 25 + cc * (bw - 50) / 3, top + 30 + r * 70,
                                                  (bw - 50) / 3 - 18, 40), P("#FFD88A" if lit else "#1B2430"))
        title(c, "KONDO", 220, 150, WHITE, 22.6, t)
        if t >= 23.48:
            s = pop(t, 23.48, 0.4)
            c.save()
            c.translate(CX, 880)
            c.scale(s, s)
            rrect(c, -330, -230, 660, 430, 40, P("#000000", 0.4, blur=16))
            rrect(c, -330, -240, 660, 430, 40, P("#F2F5F7"))
            clothesline(c, 0, -20, 0.95, t)
            red_x(c, 0, -20, 170, prog(t, 23.72, 0.4))
            c.restore()
            pill(c, CX, 1180, 520, 100, "TIADA AMPAIAN", 60, RED, WHITE, pop(t, 23.72, 0.35))
        c.restore()
    if t >= 24.75:
        a = eo(prog(t, 24.75, 0.4))
        c.saveLayerAlpha(None, int(a * 255))
        rrect(c, 60, 300, 960, 900, 40, P("#2A2F38"))
        c.drawRect(skia.Rect.MakeXYWH(720, 380, 220, 300), P("#4A5F75"))
        c.drawLine(830, 380, 830, 680, P("#2A2F38", stroke=10))
        c.drawLine(720, 530, 940, 530, P("#2A2F38", stroke=10))
        rope = skia.Path().moveTo(60, 440).quadTo(CX, 520, 1020, 440)
        c.drawPath(rope, P("#C9D3D8", stroke=6))
        for i, cc in enumerate((WHITE, BLUE, "#FFD23F", PINK, "#19D3C5")):
            k = pop(t, 25.18 + i * 0.12, 0.35)
            if k <= 0:
                continue
            sx = 170 + i * 185
            sy = 470 + 40 * math.sin(math.pi * (sx - 60) / 960) + 120
            c.save()
            c.translate(sx, sy - 120)
            c.rotate(math.sin(t * 1.5 + i) * 3)
            c.scale(k, k)
            shirt(c, 0, 120, 0.52, cc, wet=1.0, t=t + i * 0.3)
            c.restore()
        if t >= 26.6:
            sk = eo(prog(t, 26.6, 0.5))
            for i in range(7):
                ph = (t * 0.5 + i / 7) % 1
                x0 = 150 + i * 130
                pth = skia.Path().moveTo(x0, 1020 - ph * 330)
                for j in range(1, 9):
                    pth.lineTo(x0 + math.sin(j * 1.1 + t * 4 + i) * 22, 1020 - ph * 330 - j * 22)
                c.drawPath(pth, P(GREEN, 0.75 * sk * math.sin(math.pi * ph), stroke=9))
            title(c, "BERBAU!", 1060, 140, GREEN, 26.82, t, glow="#2E8B3A")
        title(c, "SIDAI DALAM RUMAH", 230, 100, WHITE, 24.84, t)
        c.restore()


def s_cadar(c, t):  # 27.9 - 31.1  "Cadar dengan selimut dah sebulan tak sempat basuh."
    cols = ["#7FA7FF", PINK, "#FFD23F", "#19D3C5", "#B48CFF", "#FF8A3D", WHITE]
    starts = [28.08, 28.3, 28.66, 28.85, 29.05, 29.25, 29.45]
    for i, (cc, st) in enumerate(zip(cols, starts)):
        if t < st:
            continue
        k = eo(prog(t, st, 0.35))
        y = 1180 - i * 95 - (1 - k) * 500
        x = 330 + (i % 2) * 24 - 12
        rrect(c, x - 230, y - 44, 460, 88, 26, P("#000000", 0.3, blur=8))
        rrect(c, x - 230, y - 48, 460, 88, 26, P(cc, k))
        for j in range(4):
            c.drawLine(x - 190 + j * 120, y - 40, x - 190 + j * 120 + 60, y + 32, P(WHITE, 0.25 * k, stroke=10))
    if t >= 28.08:
        pill(c, 330, 410, 420, 100, "CADAR + SELIMUT", 52, WHITE, INK, pop(t, 28.08, 0.35))
    if t >= 29.38:
        flips = prog(t, 29.38, 0.9)
        cal(c, 800, 720, 0.95 * pop(t, 29.3, 0.4), "TAK BASUH", f"{1 + int(flips * 29)}" if flips < 1 else "30",
            (flips * 29) % 1 if flips < 1 else 0)
        if t >= 30.0:
            pill(c, 800, 990, 380, 100, "SEBULAN!", 64, RED, WHITE, pop(t, 29.92, 0.35))
    title(c, "TAK SEMPAT BASUH", 230, 110, YELLOW, 29.92, t, glow=GOLD)


def s_reveal(c, t):  # 31.1 - 34.6  "Saya cadangkan satu benda. Coway washer dryer."
    if t < 33.04:
        title(c, "SAYA CADANGKAN", 300, 110, WHITE, 31.4, t)
        title(c, "SATU BENDA", 440, 140, YELLOW, 31.96, t, glow=GOLD)
        qa = pop(t, 32.2, 0.4)
        if qa > 0:
            text(c, "?", CX, 860, 460, YELLOW, "anton", stroke=20, shadow=1, scale=qa, rot=math.sin(t * 7) * 8,
                 glow=GOLD)
        return
    e = env(t)
    rays(c, CX, 780, 20, 1400, t * 25, TEAL, 0.32)
    sc = pop(t, 33.04, 0.5)
    draw_washer(c, CX, 800, 860 * sc, glow=TEAL, glow_a=0.6 + 0.3 * e, spin=t)
    rng = np.random.default_rng(3)
    for i in range(24):
        ang = rng.uniform(0, 6.28)
        d = eo(prog(t, 33.1, 0.9)) * rng.uniform(300, 650)
        sparkle(c, CX + math.cos(ang) * d, 800 + math.sin(ang) * d * 0.8, rng.uniform(8, 18), WHITE,
                0.9 * (1 - prog(t, 33.1, 0.9)), rot=t * 90)
    pill(c, CX, 200, 380, 90, "COWAY", 64, WHITE, INK, pop(t, 33.04, 0.35))
    title(c, "WASHER DRYER", 320, 150, YELLOW, 33.48, t, glow=GOLD)


def s_12kg(c, t):  # 34.6 - 40.9  "Basuh sampai 12 kilo. Baju satu keluarga, cadar, selimut tebal, sekali jalan."
    mv = eio(prog(t, 36.6, 0.5))
    wx, wy, wh = CX + (-250) * mv, 760 + 80 * mv, 760 - 180 * mv
    draw_washer(c, wx, wy, wh, glow=TEAL, glow_a=0.5, spin=t * 1.5)
    title(c, "BASUH SAMPAI", 210, 100, WHITE, 34.74, t)
    bs = pop(t, 35.44, 0.45) * (1 - 0.4 * mv)
    kg_badge(c, CX + (860 - CX) * mv, 600 + (420 - 600) * mv, bs, "12", "BASUH", YELLOW, t, 35.44)
    dxp, dyp = door_point(wx, wy, wh)
    if t >= 36.74:
        for i in range(4):
            s = pop(t, 37.06 + i * 0.1, 0.35)
            ix = 660 + i * 105
            icon_person(c, ix, 820, (1.0 if i < 2 else 0.75) * s, WHITE if i % 2 == 0 else SKY)
        pill(c, 820, 950, 400, 86, "SATU KELUARGA", 50, WHITE, INK, pop(t, 37.32, 0.35))
        items = [(37.4, "shirt", WHITE), (37.6, "shirt", BLUE), (37.8, "shirt", PINK), (38.3, "sheet", "#7FA7FF"),
                 (38.9, "sheet", "#B48CFF"), (39.3, "sheet", "#FFD23F"), (39.5, "shirt", "#19D3C5")]
        for st, kind, cc in items:
            if not (st <= t < st + 0.75):
                continue
            k = prog(t, st, 0.75)
            sx, sy = 820, 1120
            x = sx + (dxp - sx) * k
            y = sy + (dyp - sy) * k - 380 * math.sin(math.pi * k)
            s = 1 - 0.75 * k
            if kind == "shirt":
                shirt(c, x, y, 0.45 * s, cc, rot=k * 300)
            else:
                c.save()
                c.translate(x, y)
                c.rotate(k * 200)
                rrect(c, -120 * s, -70 * s, 240 * s, 140 * s, 22 * s, P(cc))
                c.restore()
    if t >= 38.24:
        pill(c, 820, 1120, 420, 86, "CADAR & SELIMUT", 48, PINK, WHITE, pop(t, 38.24, 0.35))
    if t >= 39.72:
        s = pop(t, 39.72, 0.4)
        c.save()
        c.translate(CX, 1215)
        c.scale(s, s)
        rrect(c, -360, -66, 720, 132, 66, P(TEAL))
        c.drawCircle(-290, 0, 44, P(WHITE))
        c.drawPath(partial(check_path(-290, 0, 46), eo(prog(t, 39.9, 0.25))), P(TEAL, stroke=12))
        text(c, "SEKALI JALAN", 40, 0, 84, WHITE, "anton")
        c.restore()


def s_9kg(c, t):  # 40.9 - 48.1  "Lepas basuh, terus keringkan sampai 9 kilo. Satu mesin. Tak payah sidai, ..."
    heat = eo(prog(t, 42.2, 0.6))
    mv = eio(prog(t, 44.5, 0.5))
    wx, wy, wh = CX, 720 - 120 * mv, 760 - 260 * mv
    draw_washer(c, wx, wy, wh, glow=ORANGE if heat > 0.5 else TEAL, glow_a=0.55, spin=t * 2.2, heat=heat)
    if heat > 0:
        for i in range(5):
            ph = (t * 0.7 + i / 5) % 1
            x0 = wx - 160 + i * 80
            y0 = wy - wh * 0.55 - ph * 260
            pth = skia.Path().moveTo(x0, y0)
            for j in range(1, 7):
                pth.lineTo(x0 + math.sin(j * 1.2 + t * 5 + i) * 14, y0 - j * 22)
            c.drawPath(pth, P(ORANGE, 0.8 * heat * math.sin(math.pi * ph) * (1 - mv), stroke=8))
    title(c, "LEPAS BASUH...", 200, 100, WHITE, 41.04, t, alpha=1 - prog(t, 42.1, 0.15))
    title(c, "TERUS KERINGKAN", 200, 110, ORANGE, 42.24, t, glow="#FF5A00", alpha=1 - mv)
    bs = pop(t, 43.38, 0.45) * (1 - mv)
    kg_badge(c, 830, 520, bs * 0.8, "9", "KERING", ORANGE, t, 43.38)
    if t >= 44.5:
        s = pop(t, 44.64, 0.4)
        c.save()
        c.translate(CX, 150)
        c.scale(s, s)
        text(c, "SATU MESIN", 0, 0, 130, YELLOW, "anton", stroke=12, shadow=1, glow=GOLD)
        c.restore()
        pill(c, CX, 930, 640, 96, "BASUH + KERING", 60, WHITE, INK, pop(t, 44.84, 0.35))
        for i, (st, lab) in enumerate(((45.58, "SIDAI"), (46.76, "TUNGGU PANAS"))):
            if t < st:
                continue
            x = 290 + i * 500
            s = pop(t, st, 0.4)
            c.save()
            c.translate(x, 1130)
            c.scale(s, s)
            rrect(c, -220, -125, 440, 250, 36, P("#000000", 0.35, blur=12))
            rrect(c, -220, -130, 440, 250, 36, P("#F2F5F7"))
            if i == 0:
                clothesline(c, 0, -10, 0.42, t)
            else:
                sun(c, 0, -30, 46, 1.0, t)
            red_x(c, 0, -25, 70, prog(t, st + 0.15, 0.35))
            text(c, lab, 0, 80, 46, INK, "anton")
            c.restore()


def s_gambar(c, t):  # 48.1 - 54.2  "Seminggu lepas itu, dia hantar gambar. Anak dia pakai baju sekolah kering, wangi."
    mv = eio(prog(t, 49.6, 0.45))
    if mv < 1:
        flips = prog(t, 48.3, 0.9)
        cal(c, CX, 700, 1.2 * pop(t, 48.16, 0.4) * (1 - mv), "SEMINGGU", f"{1 + int(flips * 6)}" if flips < 1 else "7",
            (flips * 6) % 1 if flips < 1 else 0, hcol=TEAL)
        title(c, "SEMINGGU LEPAS", 260, 120, YELLOW, 48.16, t, glow=GOLD, alpha=1 - mv)
    if t >= 49.6:
        ps = pop(t, 49.6, 0.45)
        phone(c, CX, 760, 1.0 * ps)
        rrect(c, -245, -485, 490, 130, 0, P("#075E54"))
        text(c, "Pelanggan", -125, -425, 36, WHITE, "black", align="l")
        c.drawCircle(-180, -410, 38, P(WHITE))
        mom_face(c, -180, -414, 22, closed=0, smile=0.8)
        if t >= 50.0:
            k = pop(t, 50.0, 0.4)
            c.save()
            c.translate(0, 0)
            c.scale(k, k)
            rrect(c, -210, -330, 420, 560, 26, P("#FFFFFF"))
            c.save()
            c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-195, -315, 390, 530), 18, 18))
            bgp = skia.Paint()
            bgp.setShader(skia.GradientShader.MakeLinear([skia.Point(0, -315), skia.Point(0, 215)],
                                                         [col("#8FD3FF"), col("#E9F7FF")]))
            c.drawRect(skia.Rect.MakeXYWH(-195, -315, 390, 530), bgp)
            sun(c, 120, -220, 40, 1.0, t)
            c.drawRect(skia.Rect.MakeXYWH(-195, 150, 390, 70), P("#7BD88F"))
            kid(c, 0, 190, 1.0)
            c.restore()
            c.restore()
        for i, (st, lab, cc) in enumerate(((52.56, "KERING", TEAL), (53.54, "WANGI", PINK))):
            if t < st:
                continue
            s = pop(t, st, 0.35)
            c.save()
            c.translate(-120 + i * 240, 330)
            c.scale(s, s)
            rrect(c, -110, -40, 220, 80, 40, P(cc))
            text(c, lab, 0, 0, 48, WHITE, "anton")
            c.restore()
        phone_end(c)
        if t >= 52.56:
            rng = np.random.default_rng(8)
            for i in range(14):
                ph = ((t - 52.5) * 0.6 + i / 14) % 1
                sparkle(c, rng.uniform(200, 880), 1100 - ph * 800, rng.uniform(8, 18), WHITE,
                        0.9 * math.sin(math.pi * ph), rot=t * 80)
        if t >= 53.54:
            for i in range(5):
                ph = (t * 0.45 + i / 5) % 1
                x0 = 140 + (i % 2) * 800
                pth = skia.Path().moveTo(x0, 1150 - ph * 500)
                for j in range(1, 9):
                    pth.lineTo(x0 + math.sin(j * 0.9 + t * 3 + i) * 30, 1150 - ph * 500 - j * 26)
                c.drawPath(pth, P(PINK, 0.8 * math.sin(math.pi * ph), stroke=8))


def s_tidur(c, t):  # 54.2 - 57.9  "Dia tulis, malam ini saya tidur awal."
    a = eo(prog(t, 54.2, 0.5))
    moon(c, 860, 300, 80, a)
    stars(c, t, a, seed=13, y1=1100)
    if 54.5 <= t < 55.44:
        typing(c, CX - 75, 520, t)
    if t >= 55.44:
        s = pop(t, 55.44, 0.4)
        c.save()
        c.translate(CX, 520)
        c.scale(s, s)
        rrect(c, -400, -90, 800, 180, 40, P("#000000", 0.3, blur=12))
        rrect(c, -400, -95, 800, 180, 40, P(WHITE))
        c.drawPath(skia.Path().moveTo(-300, 80).lineTo(-240, 80).lineTo(-330, 150).close(), P(WHITE))
        text(c, "\"Malam ini, saya", 0, -32, 60, INK, "black")
        text(c, "tidur awal.\"", 0, 40, 60, INK, "black")
        c.restore()
    fs = pop(t, 54.3, 0.45)
    if fs > 0:
        c.save()
        c.translate(CX, 930)
        c.scale(fs, fs)
        mom_face(c, 0, 0, 160, closed=1.0 if t >= 56.6 else 0.0, smile=eio(prog(t, 56.0, 0.5)))
        c.restore()
    if t >= 56.6:
        for i in range(3):
            ph = ((t - 56.6) * 0.6 + i / 3) % 1
            text(c, "Z", CX + 230 + ph * 110 + i * 10, 960 - ph * 240, 60 + 30 * i, "#BFD0FF", "anton",
                 alpha=math.sin(math.pi * ph))
        title(c, "TIDUR AWAL", 230, 140, "#BFD0FF", 56.6, t)


def s_masa(c, t):  # 57.9 - 65.6  "Masa itu saya sedar, orang bukan beli mesin basuh. Orang beli masa, ..."
    out = eio(prog(t, 61.5, 0.35))
    if out < 1:
        c.saveLayerAlpha(None, int((1 - out) * 255))
        if t < 59.6:
            title(c, "SAYA SEDAR...", 300, 130, WHITE, 58.42, t)
            b = pop(t, 58.06, 0.45)
            if b > 0:
                soft_circle(c, CX, 760, 300 * b, YELLOW, 0.5)
                c.drawCircle(CX, 740, 150 * b, P(YELLOW))
                rrect(c, CX - 70 * b, 860 * b + 740 * (1 - b), 140 * b, 90 * b, 16, P("#C9D3D8"))
                rays(c, CX, 740, 12, 330 * b, t * 30, YELLOW, 0.5)
        else:
            dim = t >= 60.42
            draw_washer(c, CX, 760, 640 * pop(t, 59.62, 0.45), dim=dim, glow=None if dim else TEAL)
            red_x(c, CX, 760, 260, prog(t, 60.42, 0.4))
            title(c, "ORANG BUKAN BELI", 230, 100, WHITE, 59.62, t)
            title(c, "MESIN BASUH", 350, 120, RED if dim else WHITE, 60.42, t)
        c.restore()
    if t >= 61.55:
        title(c, "ORANG BELI MASA", 220, 130, YELLOW, 61.66, t, glow=GOLD)
        cards = [(62.14, "MASA", "clock"), (63.12, "TIDUR", "moon"), (64.3, "DENGAN ANAK", "heart")]
        for i, (st, lab, kind) in enumerate(cards):
            s = pop(t, st, 0.45)
            if s <= 0:
                continue
            y = 470 + i * 270
            c.save()
            c.translate(CX, y)
            c.scale(s, s)
            rrect(c, -430, -110, 860, 220, 40, P("#000000", 0.35, blur=14))
            rrect(c, -430, -115, 860, 220, 40, P(WHITE))
            if kind == "clock":
                B.clock(c, -310, -5, 85, t, 4 * eo(prog(t, st, 1.2)))
            elif kind == "moon":
                c.drawCircle(-310, -5, 85, P("#101736"))
                moon(c, -320, -5, 50)
                text(c, "z", -250, -60, 40, "#BFD0FF", "anton")
            else:
                beat = 1 + 0.08 * math.sin(t * 8) ** 8
                c.drawPath(heart_path(-310, 0, 90 * beat), P(PINK))
            text(c, "MASA " + lab if kind != "clock" else "MASA", 60, -5, 84 if kind != "heart" else 70,
                 INK, "anton")
            c.restore()
        if t >= 64.3:
            for i in range(8):
                ph = ((t - 64.4) * 0.45 + i / 8) % 1
                c.drawPath(heart_path(150 + (i * 137) % 800, 1250 - ph * 1000, 26), P(PINK, (1 - ph) * 0.8))


def s_musim(c, t):  # 65.6 - 70.4  "Musim hujan dah sampai. Kalau korang pun penat kejar matahari ..."
    out = eio(prog(t, 67.2, 0.35))
    if out < 1:
        c.saveLayerAlpha(None, int((1 - out) * 255))
        s = pop(t, 65.74, 0.5)
        cloud(c, CX, 640, 2.1 * s, "#7D8C9C")
        cloud(c, CX + 40, 600, 1.7 * s, "#A9B6C4")
        if t >= 66.3:
            k = decay(t, 66.3, 6)
            bolt = skia.Path().moveTo(CX + 20, 780).lineTo(CX - 60, 960).lineTo(CX + 10, 960).lineTo(CX - 50, 1130)
            c.drawPath(bolt, P(YELLOW, 0.4 + 0.6 * k, stroke=22))
        title(c, "MUSIM HUJAN", 230, 150, SKY, 65.74, t)
        pill(c, CX, 370, 400, 90, "DAH SAMPAI", 56, WHITE, INK, pop(t, 66.3, 0.35))
        c.restore()
    if t >= 67.2:
        k = eo(prog(t, 67.3, 0.5))
        chase = (t - 67.3) * 60
        sx = 820 + 40 * math.sin(t * 2)
        sun(c, sx, 560 - 30 * math.sin(t * 3), 90, k, t)
        run_x = 260 + 15 * math.sin(t * 2)
        B.person(c, run_x, 1180, 1.2, body="#3E5C76", walk=t * 14, alpha=k)
        for i in range(3):
            ph = (t * 1.5 + i / 3) % 1
            drop(c, run_x + 40 + i * 20, 760 - ph * 40, 10, SKY, k * (1 - ph))
        for i in range(3):
            c.drawLine(run_x - 120 - i * 30, 900 + i * 60, run_x - 220 - i * 30 - (chase % 30), 900 + i * 60,
                       P(WHITE, 0.5 * k, stroke=8))
        title(c, "PENAT KEJAR", 230, 130, WHITE, 68.22, t)
        title(c, "MATAHARI?", 360, 150, YELLOW, 68.6, t, glow=GOLD)


def s_jom(c, t):  # 70.4 - 71.5  "jom tengok dulu."
    rays(c, CX, 760, 20, 1400, t * 30, YELLOW, 0.25)
    draw_washer(c, CX, 930, 580 * pop(t, 70.45, 0.4), glow=TEAL, glow_a=0.5, spin=t)
    title(c, "JOM", 280, 260, YELLOW, 70.52, t, glow=GOLD, rot=-4)
    title(c, "TENGOK DULU!", 470, 140, WHITE, 70.7, t, rot=-4)
    confetti(c, t, 70.52)


CTA = [(71.78, "ADA PAKEJ BULANAN", WHITE), (72.86, "TAKLAH BERAT SANGAT", YELLOW)]


def s_cta(c, t):  # 71.5 - 74.1
    e = env(t)
    rays(c, CX, 560, 18, 900, t * 20, TEAL, 0.28)
    draw_washer(c, CX, 580, 640 * pop(t, 71.55, 0.45) * (1 + 0.02 * e), glow=TEAL, glow_a=0.5 + 0.3 * e, spin=t)
    rrect(c, CX - 330, 120, 660, 92, 46, P(TEAL, pop(t, 71.55, 0.4)))
    text(c, "COWAY WASHER DRYER", CX, 166, 48, WHITE, "black", scale=pop(t, 71.55, 0.4))
    text(c, "BASUH 12 KG  •  KERING 9 KG", CX, 262, 46, YELLOW, "black", stroke=8, scale=pop(t, 71.7, 0.4))
    for i, (st, label, colr) in enumerate(CTA):
        k = eo(prog(t, st, 0.35))
        if k <= 0:
            continue
        y = 1020 + i * 140
        x = CX + (1 - k) * 700
        rrect(c, x - 440, y - 54, 880, 108, 54, P("#000000", 0.35, blur=10))
        rrect(c, x - 440, y - 58, 880, 108, 54, P("#0B2E36", 0.92))
        rrect(c, x - 440, y - 58, 880, 108, 54, P(TEAL, 0.9, stroke=4))
        c.drawCircle(x - 380, y - 4, 38, P(TEAL))
        c.drawPath(partial(check_path(x - 380, y - 4, 40), eo(prog(t, st + 0.15, 0.25))), P(WHITE, stroke=10))
        text(c, label, x - 320, y - 4, 56, colr, "black", align="l", scale=1 + 0.08 * decay(t, st, 6))


def s_end(c, t):  # 74.1 - 80
    e = env(t)
    rays(c, CX, 600, 20, 1100, t * 18, TEAL, 0.3 + 0.2 * e)
    draw_washer(c, CX, 560, 640 * pop(t, 74.15, 0.45) * (1 + 0.015 * math.sin(t * 2)), glow=TEAL,
                glow_a=0.6 + 0.3 * e, spin=t)
    B.button(c, CX, 1040, 760, 130, "DM SAYA", YELLOW, INK, "chat", pop(t, 74.16, 0.4), 74.5, t)
    B.button(c, CX, 1200, 760, 130, "LINK DI BIO", WHITE, INK, "link", pop(t, 75.1, 0.4), 75.5, t)
    if t >= 76.3:
        k = eo(prog(t, 77.0, 0.5))
        text(c, "SAYA", CX, 1335, 50, "#BFE9E5", "black", scale=pop(t, 76.3, 0.3))
        text(c, "ALIFF SHAFIQ", CX, 1420, 120, WHITE, "anton", stroke=12, shadow=1, scale=pop(t, 77.0, 0.4),
             glow=TEAL)
        c.drawLine(CX - 300 * k, 1500, CX + 300 * k, 1500, P(YELLOW, stroke=8))


SCENES = [
    (0.0, 2.0, s_hook), (2.0, 6.3, s_mesej), (6.3, 9.4, s_malam), (9.4, 15.0, s_chat), (15.0, 17.4, s_esok),
    (17.4, 21.7, s_gosok), (21.7, 27.9, s_kondo), (27.9, 31.1, s_cadar), (31.1, 34.6, s_reveal),
    (34.6, 40.9, s_12kg), (40.9, 48.1, s_9kg), (48.1, 54.2, s_gambar), (54.2, 57.9, s_tidur),
    (57.9, 65.6, s_masa), (65.6, 70.4, s_musim), (70.4, 71.5, s_jom), (71.5, 74.1, s_cta),
    (74.1, DUR + 1, s_end),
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
    draw_rain(c, t)
    B.draw_captions(c, t)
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
