#!/usr/bin/env python3
"""Render the Coway dryer-modes explainer (1080x1920, 30 fps, 44 s): Cupboard, Wearable,
Easy Iron and Anti-Wrinkle. Drawn with Skia and timed to assets/dryer-voiceover.mp3
(word times from a Whisper transcript, see VOICE below).

    python3 video/dryer_render.py                       # -> output/_dryer_video_only.mp4
    python3 video/dryer_render.py --still 9.5 a.png     # one frame, for checking
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
import skia
from PIL import Image

import render as R
from render import (CX, FPS, GOLD, INK, TEAL, WHITE, YELLOW, H, P, W, clamp, col, eio, eo, eob, hx, mix,
                    pop, prog, rrect, soft_circle, sparkle, text, tw)

REPO = R.REPO
DUR = 45.0
NFRAMES = int(round(DUR * FPS))
L, RT = 90, 990  # content margins (keeps clear of the TikTok side buttons)

# ------------------------------------------------------------------ timeline
T_HOOK, T_OVER, T_M1, T_M2, T_M3, T_M4, T_SUM, T_CTA = 0.0, 3.3, 4.95, 12.9, 19.5, 27.85, 35.35, 39.75
MODE_T = [T_M1, T_M2, T_M3, T_M4]
# when the voice says, in each mode: "Mod N" / the mode name / first point / second point
VOICE = [(5.0, 6.28, 7.04, 10.18), (12.94, 14.32, 15.06, 16.88), (19.54, 20.94, 22.0, 25.64),
         (27.88, 29.26, 29.98, 32.98)]
# the same, as seconds from each mode scene's start
KK = [dict(chip=c - t0, title=ti - t0, sub=ti - t0 + 0.3, ill=ti - t0 + 0.25, meter=b1 - t0 - 0.25,
           b1=b1 - t0, b2=b2 - t0) for t0, (c, ti, b1, b2) in zip(MODE_T, VOICE)]
K_ILL = 0.6  # illustrations are written as if they start 0.6 s into their scene; make_mode shifts them

MODES = [
    dict(name="CUPBOARD", sub="KERING ALMARI", col="#4DB2FF", bg=("#0E3A66", "#04101E"), dry=1.0,
         tag="PALING KERING", use="Simpan terus dalam almari",
         b=[("Kering sepenuhnya,", "terus lipat & simpan"), ("Sesuai: tuala, cadar,", "baju harian, jeans")]),
    dict(name="WEARABLE", sub="SIAP PAKAI", col="#2FE0B0", bg=("#0A4744", "#021412"), dry=0.8,
         tag="KERING, BOLEH PAKAI", use="Nak pakai segera",
         b=[("Cukup kering untuk", "terus dipakai"), ("Lebih cepat & lebih", "lembut pada fabrik")]),
    dict(name="EASY IRON", sub="MUDAH GOSOK", col="#FFB547", bg=("#4C2D0C", "#140A02"), dry=0.58,
         tag="SEDIKIT LEMBAP", use="Baju yang perlu digosok",
         b=[("Sengaja tinggal sedikit", "lembap dalam kain"), ("Kedut cepat hilang: kemeja,", "baju kurung, slack")]),
    dict(name="ANTI-WRINKLE", sub="ANTI-KEDUT", col="#C495FF", bg=("#311A5E", "#0B0518"), dry=None,
         tag="FUNGSI TAMBAHAN", use="Lambat keluarkan baju",
         b=[("Lepas kering, dram pusing", "sekali-sekala"), ("Lambat keluarkan baju?", "Tak berkedut!")]),
]

PALETTE = [(T_HOOK, "#0C2F52", "#030B16", "#4DB2FF"), (T_OVER, "#123056", "#040A16", "#7FC8FF")] + \
          [(t, m["bg"][0], m["bg"][1], m["col"]) for t, m in zip(MODE_T, MODES)] + \
          [(T_SUM, "#0C2F52", "#030B16", "#4DB2FF"), (T_CTA, "#04424A", "#011218", TEAL)]


def palette(t):
    cur = [hx(x) for x in PALETTE[0][1:]]
    for k in PALETTE[1:]:
        if t >= k[0] - 0.25:
            f = eio(prog(t, k[0] - 0.25, 0.6))
            cur = [mix(cur[i], k[1 + i], f) for i in range(3)]
    return cur


_rng = np.random.default_rng(11)
PARTS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(5, 26), _rng.uniform(0.05, 0.18),
          _rng.uniform(25, 70), _rng.uniform(0, 6.28)) for _ in range(36)]


def load_env():
    """Voice loudness per video frame, 0..1."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(REPO, "assets", "dryer-voiceover.mp3"),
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


def draw_bg(c, t):
    top, bot, glow = palette(t)
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [col(top), col(bot)]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    e = env(t)
    soft_circle(c, CX, 760, 780 + 40 * math.sin(t * 1.3) + 120 * e, glow, 0.2 + 0.18 * e)
    for x, y, r, a, sp, ph in PARTS:  # warm air bubbles drifting up
        yy = (y - t * sp) % (H + 100) - 50
        xx = x + math.sin(t * 0.8 + ph) * 34
        soft_circle(c, xx, yy, r, glow, a)


def draw_overlay(c, t, frame):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.42), H * 0.75,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.55)],
                                               [0, 0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    g = skia.Paint()
    g.setAlphaf(0.06)
    g.setBlendMode(skia.BlendMode.kOverlay)
    c.drawImageRect(R.GRAIN[frame % len(R.GRAIN)], skia.Rect.MakeWH(W, H), skia.SamplingOptions(), g)
    for tf in FLASHES:
        a = 0.45 * math.exp(-(t - tf) * 14) if t >= tf else 0
        if a > 0.01:
            c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, a))


FLASHES = [1.04] + MODE_T + [T_SUM]
IMPACTS = [(1.04, 26)] + [(v[1], 14) for v in VOICE] + [(T_CTA + 0.77, 14)]


def camera(t):
    dx = dy = z = 0.0
    for ti, amp in IMPACTS:
        if t >= ti:
            k = math.exp(-(t - ti) * 9)
            dx += amp * k * math.sin((t - ti) * 73)
            dy += amp * k * math.cos((t - ti) * 57)
            z += 0.04 * (amp / 25) * math.exp(-(t - ti) * 6)
    return dx, dy, 1 + z


# ------------------------------------------------------------------ drawings
def shirt_path(s, collar=False):
    """T-shirt outline centred on (0, 0), about 2*s wide."""
    p = skia.Path()
    pts = [(0.3, -0.75), (0.62, -0.68), (1.0, -0.33), (0.8, -0.05), (0.55, -0.24), (0.55, 0.85),
           (-0.55, 0.85), (-0.55, -0.24), (-0.8, -0.05), (-1.0, -0.33), (-0.62, -0.68), (-0.3, -0.75)]
    p.moveTo(-0.3 * s, -0.75 * s)
    p.quadTo(0, (-0.5 if not collar else -0.4) * s, 0.3 * s, -0.75 * s)
    for x, y in pts[1:]:
        p.lineTo(x * s, y * s)
    p.close()
    return p


def draw_shirt(c, x, y, s, colr, rot=0.0, collar=False, alpha=1.0):
    if alpha <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    pth = shirt_path(s, collar)
    c.save()
    c.translate(0, s * 0.06)
    c.drawPath(pth, P("#000000", 0.35 * alpha, blur=s * 0.08))
    c.restore()
    c.drawPath(pth, P(colr, alpha))
    shade = col(mix(colr, "#000000", 0.18), alpha)
    sp = skia.Paint(AntiAlias=True, Color=shade, Style=skia.Paint.kStroke_Style, StrokeWidth=s * 0.035)
    sp.setStrokeJoin(skia.Paint.kRound_Join)
    c.drawPath(pth, sp)
    if collar:
        for sg in (-1, 1):
            cp = skia.Path().moveTo(sg * 0.3 * s, -0.75 * s).lineTo(sg * 0.02 * s, -0.42 * s) \
                .lineTo(sg * 0.18 * s, -0.36 * s).close()
            c.drawPath(cp, P(mix(colr, WHITE, 0.5), alpha))
            c.drawPath(cp, sp)
        for i in range(4):
            c.drawCircle(0, (-0.25 + i * 0.27) * s, s * 0.035, P(mix(colr, "#000000", 0.3), alpha))
    c.restore()


def iron_path(s):
    p = skia.Path()
    p.moveTo(-0.95 * s, 0.3 * s)
    p.lineTo(1.0 * s, 0.3 * s)
    p.cubicTo(0.85 * s, 0.0, 0.55 * s, -0.32 * s, 0.15 * s, -0.36 * s)
    p.lineTo(-0.85 * s, -0.36 * s)
    p.quadTo(-1.0 * s, -0.36 * s, -0.98 * s, -0.1 * s)
    p.close()
    return p


def draw_iron(c, x, y, s, colr, alpha=1.0):
    c.save()
    c.translate(x, y)
    hp = skia.Path().moveTo(-0.62 * s, -0.36 * s).cubicTo(-0.6 * s, -0.9 * s, 0.1 * s, -0.9 * s, 0.2 * s, -0.36 * s)
    c.drawPath(hp, P("#22303A", alpha, stroke=s * 0.17))
    c.drawPath(iron_path(s), P(colr, alpha))
    rrect(c, -0.97 * s, 0.2 * s, 1.93 * s, 0.14 * s, 0.06 * s, P("#D9E1E8", alpha))
    c.drawCircle(-0.35 * s, -0.08 * s, 0.11 * s, P(WHITE, 0.85 * alpha))
    c.restore()


def wardrobe_icon(c, x, y, s, colr, alpha=1.0):
    rrect(c, x - 0.7 * s, y - 0.95 * s, 1.4 * s, 1.85 * s, 0.14 * s, P(colr, alpha))
    c.drawLine(x, y - 0.85 * s, x, y + 0.8 * s, P(INK, 0.6 * alpha, stroke=0.07 * s))
    for sg in (-1, 1):
        c.drawLine(x + sg * 0.14 * s, y - 0.2 * s, x + sg * 0.14 * s, y + 0.15 * s, P(INK, 0.8 * alpha, stroke=0.09 * s))
    for sg in (-1, 1):
        rrect(c, x + sg * 0.45 * s - 0.1 * s, y + 0.9 * s, 0.2 * s, 0.12 * s, 0.03 * s, P(colr, alpha))


def rotate_icon(c, x, y, r, colr, alpha=1.0, rot=0.0, width=None):
    width = width or r * 0.22
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    for k in (0, 180):
        arc = skia.Path().addArc(skia.Rect.MakeXYWH(-r, -r, 2 * r, 2 * r), k + 20, 120)
        c.drawPath(arc, P(colr, alpha, stroke=width))
        a = math.radians(k + 140)
        tx, ty = math.cos(a) * r, math.sin(a) * r
        d = math.radians(k + 140 + 90)  # tangent direction
        ux, uy = math.cos(d), math.sin(d)
        nx, ny = math.cos(a), math.sin(a)
        hs = width * 1.9
        head = skia.Path().moveTo(tx + ux * hs, ty + uy * hs).lineTo(tx + nx * hs * 0.9, ty + ny * hs * 0.9) \
            .lineTo(tx - nx * hs * 0.9, ty - ny * hs * 0.9).close()
        c.drawPath(head, P(colr, alpha))
    c.restore()


def drop_path(x, y, s):
    p = skia.Path()
    p.moveTo(x, y - s)
    p.cubicTo(x + s * 0.2, y - s * 0.5, x + s * 0.65, y - s * 0.05, x + s * 0.62, y + s * 0.3)
    p.cubicTo(x + s * 0.6, y + s * 0.75, x - s * 0.6, y + s * 0.75, x - s * 0.62, y + s * 0.3)
    p.cubicTo(x - s * 0.65, y - s * 0.05, x - s * 0.2, y - s * 0.5, x, y - s)
    return p


def stopwatch(c, x, y, r, ang, colr, alpha=1.0):
    rrect(c, x - r * 0.18, y - r * 1.32, r * 0.36, r * 0.22, r * 0.05, P(WHITE, alpha))
    c.drawLine(x + r * 0.7, y - r * 0.7, x + r * 0.86, y - r * 0.86, P(WHITE, alpha, stroke=r * 0.14))
    c.drawCircle(x, y, r * 1.08, P("#000000", 0.35 * alpha, blur=r * 0.12))
    c.drawCircle(x, y, r, P(WHITE, alpha))
    c.drawCircle(x, y, r * 0.84, P("#0B1D26", alpha))
    sweep = skia.Path()
    sweep.moveTo(x, y)
    sweep.arcTo(skia.Rect.MakeXYWH(x - r * 0.78, y - r * 0.78, r * 1.56, r * 1.56), -90, ang, False)
    sweep.close()
    c.drawPath(sweep, P(colr, 0.45 * alpha))
    for i in range(12):
        a = math.radians(i * 30)
        c.drawLine(x + math.sin(a) * r * 0.66, y - math.cos(a) * r * 0.66, x + math.sin(a) * r * 0.76,
                   y - math.cos(a) * r * 0.76, P(WHITE, 0.7 * alpha, stroke=r * 0.04))
    a = math.radians(ang)
    c.drawLine(x, y, x + math.sin(a) * r * 0.7, y - math.cos(a) * r * 0.7, P(colr, alpha, stroke=r * 0.09))
    c.drawCircle(x, y, r * 0.09, P(WHITE, alpha))


CLOTHES = [("#FF6B8B", 0), ("#FFD23F", 72), ("#4DB2FF", 144), ("#2FE0B0", 216), ("#FFFFFF", 288)]


def draw_dryer(c, x, y, s, drum_ang, display="", disp_col="#2FE0B0", glow=None, alpha=1.0):
    """Generic front-load dryer centred on (x, y); 520*s wide, 640*s tall."""
    bw, bh = 520 * s, 640 * s
    c.save()
    if alpha < 0.999:
        c.saveLayerAlpha(None, int(alpha * 255))
    if glow:
        soft_circle(c, x, y + 50 * s, 420 * s, glow, 0.35)
    c.drawOval(skia.Rect.MakeXYWH(x - bw * 0.48, y + bh * 0.47, bw * 0.96, bh * 0.08), P("#000000", 0.5, blur=18 * s))
    body = skia.Paint(AntiAlias=True)
    body.setShader(skia.GradientShader.MakeLinear([skia.Point(x - bw / 2, 0), skia.Point(x + bw / 2, 0)],
                                                  [col("#E9EEF2"), col("#FFFFFF"), col("#D5DCE2")], [0, 0.45, 1]))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - bw / 2, y - bh / 2, bw, bh), 34 * s, 34 * s), body)
    # control panel
    py = y - bh / 2
    c.drawLine(x - bw / 2 + 20 * s, py + 120 * s, x + bw / 2 - 20 * s, py + 120 * s, P("#C3CCD3", stroke=4 * s))
    rrect(c, x - 60 * s, py + 34 * s, 190 * s, 56 * s, 12 * s, P("#14232C"))
    if display:
        text(c, display, x + 35 * s, py + 62 * s, 34 * s, disp_col, "xb", glow=disp_col)
    c.drawCircle(x - 160 * s, py + 62 * s, 34 * s, P("#C9D2D9"))
    c.drawCircle(x - 160 * s, py + 62 * s, 26 * s, P("#EEF2F5"))
    c.drawLine(x - 160 * s, py + 62 * s, x - 160 * s, py + 40 * s, P("#7A8A96", stroke=6 * s))
    for i in range(3):
        c.drawCircle(x + 175 * s + (i % 2) * 0, py + 42 * s + i * 20 * s, 6 * s, P("#9FB0BC"))
    # door
    dx, dy, r = x, y + 50 * s, 205 * s
    c.drawCircle(dx, dy, r + 14 * s, P("#000000", 0.25, blur=10 * s))
    ring = skia.Paint(AntiAlias=True)
    ring.setShader(skia.GradientShader.MakeLinear([skia.Point(dx, dy - r), skia.Point(dx, dy + r)],
                                                  [col("#F4F7F9"), col("#9AA8B3")]))
    c.drawCircle(dx, dy, r, ring)
    gr = r * 0.8
    glass = skia.Paint(AntiAlias=True)
    glass.setShader(skia.GradientShader.MakeRadial(skia.Point(dx, dy), gr, [col("#2B4A63"), col("#0E1E2B")]))
    c.drawCircle(dx, dy, gr, glass)
    c.save()
    c.clipPath(skia.Path().addCircle(dx, dy, gr * 0.97), doAntiAlias=True)
    c.translate(dx, dy)
    c.rotate(drum_ang)
    for colr, a0 in CLOTHES:
        a = math.radians(a0)
        cx_, cy_ = math.cos(a) * gr * 0.5, math.sin(a) * gr * 0.5
        c.save()
        c.translate(cx_, cy_)
        c.rotate(a0 + 30)
        rrect(c, -gr * 0.28, -gr * 0.16, gr * 0.56, gr * 0.32, gr * 0.14, P(colr, 0.92))
        c.restore()
    for i in range(3):  # drum paddles
        c.save()
        c.rotate(i * 120)
        rrect(c, gr * 0.78, -gr * 0.06, gr * 0.22, gr * 0.12, gr * 0.04, P("#5D7385"))
        c.restore()
    c.restore()
    hl = skia.Path().addArc(skia.Rect.MakeXYWH(dx - gr * 0.8, dy - gr * 0.8, gr * 1.6, gr * 1.6), 200, 70)
    c.drawPath(hl, P(WHITE, 0.45, stroke=gr * 0.07))
    rrect(c, dx + r - 6 * s, dy - 40 * s, 22 * s, 80 * s, 10 * s, P("#AEBBC5"))
    if alpha < 0.999:
        c.restore()
    c.restore()


def chip(c, x, y, label, bg, fg=INK, size=40, s=1.0, rot=0.0, fnt="black"):
    if s <= 0.01:
        return
    w = tw(label, size, fnt) + size * 1.1
    h = size * 1.6
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    rrect(c, -w / 2, -h / 2 + 6, w, h, h / 2, P("#000000", 0.35, blur=8))
    rrect(c, -w / 2, -h / 2, w, h, h / 2, P(bg))
    text(c, label, 0, 0, size, fg, fnt)
    c.restore()


def mode_icon(c, i, x, y, s, colr, t=0.0):
    if i == 0:
        wardrobe_icon(c, x, y, s * 0.9, colr)
    elif i == 1:
        draw_shirt(c, x, y + s * 0.05, s * 0.95, colr)
    elif i == 2:
        draw_iron(c, x, y + s * 0.2, s * 0.85, colr)
    else:
        rotate_icon(c, x, y, s * 0.8, colr, rot=t * 90, width=s * 0.2)


# ------------------------------------------------------------------ scenes
def s_hook(c, t):
    spin = t * 520
    sd = pop(t, 0.0, 0.5)
    c.save()
    c.translate(CX, 930)
    c.scale(sd, sd)
    c.translate(-CX, -930)
    draw_dryer(c, CX, 930, 0.92, spin, "ON", glow="#4DB2FF")
    c.restore()
    # mode icons orbiting the dryer
    for i, m in enumerate(MODES):
        a = pop(t, 1.45 + i * 0.12, 0.4)
        if a <= 0:
            continue
        ang = math.radians(-150 + i * 100 + t * 14)
        ox, oy = CX + math.cos(ang) * 420, 930 + math.sin(ang) * 300
        oy += math.sin(t * 3 + i) * 10
        c.save()
        c.translate(ox, oy)
        c.scale(a, a)
        c.drawCircle(0, 6, 82, P("#000000", 0.35, blur=10))
        c.drawCircle(0, 0, 82, P(INK))
        c.drawCircle(0, 0, 82, P(m["col"], stroke=8))
        mode_icon(c, i, 0, 0, 46, m["col"], t)
        c.restore()
    text(c, "DRYER COWAY", CX, 250, 104, WHITE, "anton", stroke=14, shadow=1, scale=pop(t, 0.0))
    s4 = pop(t, 1.04, 0.45)
    text(c, "ADA 4 MOD!", CX, 400, 176, YELLOW, "anton", stroke=18, shadow=1, glow=GOLD, scale=s4,
         rot=-3 * (1 - clamp(t - 1.04)))
    chip(c, CX, 1420, "KORANG GUNA YANG MANA?", WHITE, INK, 48, s=pop(t, 2.0))


def s_over(c, t):
    lt = t - T_OVER
    text(c, "JOM KENAL", CX, 250, 120, WHITE, "anton", stroke=14, shadow=1, scale=pop(lt, 0.1))
    text(c, "SATU-SATU", CX, 385, 120, YELLOW, "anton", stroke=14, shadow=1, glow=GOLD, scale=pop(lt, 0.74))
    tw_, th = 420, 380
    for i, m in enumerate(MODES):
        s = pop(lt, 0.3 + i * 0.2, 0.42)
        if s <= 0:
            continue
        x = CX + (-1 if i % 2 == 0 else 1) * 228
        y = 720 + (i // 2) * 430
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        rrect(c, -tw_ / 2, -th / 2 + 10, tw_, th, 40, P("#000000", 0.4, blur=14))
        rrect(c, -tw_ / 2, -th / 2, tw_, th, 40, P("#0B1A26", 0.92))
        rrect(c, -tw_ / 2, -th / 2, tw_, th, 40, P(m["col"], stroke=7))
        c.drawCircle(-tw_ / 2 + 52, -th / 2 + 52, 34, P(m["col"]))
        text(c, str(i + 1), -tw_ / 2 + 52, -th / 2 + 52, 46, INK, "anton")
        mode_icon(c, i, 0, -40, 92, m["col"], lt)
        nm = m["name"]
        sz = min(64, 360 / max(1, tw(nm, 64) / 64))
        text(c, nm, 0, th / 2 - 92, sz, WHITE, "anton")
        text(c, m["sub"], 0, th / 2 - 40, 30, m["col"], "xb")
        c.restore()


def mode_header(c, i, lt):
    m = MODES[i]
    chip(c, CX, 205, f"MOD {i + 1} / 4", m["col"], INK, 40, s=pop(lt, KK[i]["chip"]))
    nm = m["name"]
    size = min(176, 900 / (tw(nm, 176) / 176))
    text(c, nm, CX, 345, size, m["col"], "anton", stroke=16, shadow=1, glow=m["col"], scale=pop(lt, KK[i]["title"], 0.45))
    text(c, m["sub"], CX, 470, 60, WHITE, "black", stroke=10, shadow=1, scale=pop(lt, KK[i]["sub"]))


def meter(c, i, lt):
    m = MODES[i]
    K_METER = KK[i]["meter"]
    a = eo(prog(lt, K_METER - 0.3, 0.35))
    if a <= 0.004:
        return
    y0 = 1065
    c.save()
    c.translate(0, (1 - a) * 30)
    if m["dry"] is None:  # anti-wrinkle: an add-on, not a dryness level
        text(c, "SELEPAS KERING:", L, y0, 36, WHITE, "xb", alpha=a, align="l")
        chip(c, RT - tw(m["tag"], 34, "black") / 2 - 20, y0, m["tag"], m["col"], INK, 34, s=a)
        bx, by = L, y0 + 45
        rrect(c, bx, by, RT - L, 66, 33, P("#000000", 0.35 * a))
        labels = ["PUSING", "REHAT", "PUSING", "REHAT", "PUSING"]
        seg = (RT - L - 20) / len(labels)
        for k, lab in enumerate(labels):
            s = pop(lt, K_METER + k * 0.18, 0.3)
            if s <= 0:
                continue
            xx = bx + 10 + seg * k + seg / 2
            on = lab == "PUSING"
            rrect(c, xx - seg / 2 + 5, by + 8, seg - 10, 50, 25, P(m["col"] if on else "#26364A", a * s))
            text(c, lab, xx, by + 33, 26, INK if on else "#9FB3C8", "black", alpha=a, scale=s)
        c.restore()
        return
    text(c, "TAHAP KERING", L, y0, 36, WHITE, "xb", alpha=a, align="l")
    text(c, m["tag"], RT, y0, 36, m["col"], "black", alpha=a, align="r")
    by, bh = y0 + 40, 46
    rrect(c, L, by, RT - L, bh, bh / 2, P("#000000", 0.4 * a))
    f = m["dry"] * eo(prog(lt, K_METER, 1.0))
    if f > 0.01:
        p = skia.Paint(AntiAlias=True)
        p.setShader(skia.GradientShader.MakeLinear([skia.Point(L, 0), skia.Point(RT, 0)],
                                                   [col("#5AA9FF", a), col(m["col"], a)]))
        rrect(c, L + 5, by + 5, (RT - L - 10) * f, bh - 10, (bh - 10) / 2, p)
        c.drawCircle(L + 5 + (RT - L - 10) * f, by + bh / 2, 15, P(WHITE, a))
    c.drawPath(drop_path(L + 26, by + bh + 27, 12), P("#7CC4FF", a))
    text(c, "LEMBAP", L + 50, by + bh + 28, 24, "#9FC6E8", "xb", alpha=a, align="l")
    text(c, "KERING", RT, by + bh + 28, 24, "#FFE7A8", "xb", alpha=a, align="r")
    c.restore()


def bullets(c, i, lt):
    m = MODES[i]
    for k, (l1, l2) in enumerate(m["b"]):
        s = pop(lt, (KK[i]["b1"], KK[i]["b2"])[k], 0.4)
        if s <= 0:
            continue
        y = 1280 + k * 148
        c.save()
        c.translate(CX, y)
        c.scale(s, s)
        c.translate(-CX, -y)
        rrect(c, L, y - 62 + 8, RT - L, 128, 30, P("#000000", 0.35, blur=10))
        rrect(c, L, y - 62, RT - L, 128, 30, P("#0B1A26", 0.9))
        c.drawCircle(L + 64, y, 38, P(m["col"]))
        c.drawPath(R.check_path(L + 64, y + 2, 34), P(INK, stroke=9))
        text(c, l1, L + 128, y - 24, 42, WHITE, "bold", align="l")
        text(c, l2, L + 128, y + 28, 42, m["col"], "bold", align="l")
        c.restore()


def ill_cupboard(c, lt):
    x, y, w, h = CX, 790, 420, 440
    li = lt - K_ILL
    a = eo(prog(li, 0, 0.35))
    if a <= 0:
        return
    c.save()
    c.translate(0, (1 - a) * 60)
    c.drawOval(skia.Rect.MakeXYWH(x - w * 0.55, y + h / 2 - 16, w * 1.1, 40), P("#000000", 0.45, blur=16))
    wood = skia.Paint(AntiAlias=True)
    wood.setShader(skia.GradientShader.MakeLinear([skia.Point(x - w / 2, 0), skia.Point(x + w / 2, 0)],
                                                  [col("#B97A45"), col("#D99A5F"), col("#A86A38")]))
    rrect(c, x - w / 2 - 18, y - h / 2 - 18, w + 36, h + 36, 22, wood)
    rrect(c, x - w / 2, y - h / 2, w, h, 10, P("#3B2414"))
    for k in range(3):  # shelves + folded clothes
        sy = y - h / 2 + 140 * (k + 1)
        c.drawLine(x - w / 2, sy, x + w / 2, sy, P("#C48650", stroke=12, cap=False))
        for j in range(3):
            idx = k * 3 + j
            ft = 0.55 + idx * 0.13
            d = eob(prog(li, ft, 0.35))
            if li < ft:
                continue
            colr = ["#FF6B8B", "#FFFFFF", "#4DB2FF", "#FFD23F", "#2FE0B0", "#FF9F5A", "#C495FF", "#FFFFFF", "#7FD3FF"][idx]
            fx = x - w / 2 + 75 + j * 135
            stack = 3 if j != 1 else 2
            for q in range(stack):
                fy = sy - 22 - q * 30 - (1 - d) * 120
                rrect(c, fx - 52, fy - 13, 104, 28, 9, P(colr))
                c.drawLine(fx - 40, fy + 4, fx + 40, fy + 4, P(mix(colr, "#000000", 0.2), stroke=3))
    op = eob(prog(li, 0.15, 0.55), 1.2)
    for sg in (-1, 1):  # doors swing open
        dw = (w / 2) * (1 - 0.82 * op)
        x0 = x - w / 2 if sg < 0 else x + w / 2 - dw
        door = skia.Paint(AntiAlias=True)
        door.setShader(skia.GradientShader.MakeLinear([skia.Point(x0, 0), skia.Point(x0 + dw, 0)],
                                                      [col("#D59A62"), col(mix("#C98B52", "#7A4A25", op * 0.6))]))
        c.drawRect(skia.Rect.MakeXYWH(x0, y - h / 2, dw, h), door)
        c.drawRect(skia.Rect.MakeXYWH(x0, y - h / 2, dw, h), P("#8A5630", stroke=4, cap=False))
        hxp = x0 + (dw - 24 if sg < 0 else 24)
        c.drawLine(hxp, y - 30, hxp, y + 30, P("#F2E2C8", stroke=10))
    for k in range(5):
        st = 2.0 + k * 0.22
        sa = math.sin(math.pi * prog(li, st, 0.8))
        sparkle(c, x - 230 + k * 115, y - 250 + (k % 2) * 520, 22, "#FFF4C8", sa, rot=li * 90)
    c.restore()


def ill_wearable(c, lt):
    li = lt - K_ILL
    a = eo(prog(li, 0, 0.35))
    if a <= 0:
        return
    sx, sy = CX - 110, 800 + math.sin(lt * 2.4) * 12
    for k in range(4):  # warm air
        ph = (lt * 0.9 + k * 0.25) % 1
        pth = skia.Path()
        x0 = sx - 150 + k * 100
        for q in range(16):
            yy = sy - 190 - q * 6 - ph * 50
            xx = x0 + math.sin(q * 0.5 + lt * 4 + k) * 12
            pth.moveTo(xx, yy) if q == 0 else pth.lineTo(xx, yy)
        c.drawPath(pth, P("#FFE7A8", a * 0.7 * math.sin(math.pi * ph), stroke=8))
    sc = 0.6 + 0.4 * eob(prog(li, 0, 0.45))
    draw_shirt(c, sx, sy, 230 * sc, "#2FE0B0", rot=math.sin(lt * 1.7) * 3, alpha=a)
    b = pop(lt, K_ILL + 1.0, 0.4)
    if b > 0:
        c.save()
        c.translate(sx + 160, sy - 150)
        c.scale(b, b)
        c.drawCircle(0, 4, 58, P("#000000", 0.35, blur=8))
        c.drawCircle(0, 0, 58, P(YELLOW))
        c.drawPath(R.check_path(0, 3, 54), P(INK, stroke=13))
        c.restore()
    ang = 300 * eo(prog(li, 0.2, 1.3))
    sw = pop(lt, K_ILL + 0.3, 0.4)
    if sw > 0:
        c.save()
        c.translate(CX + 270, 760)
        c.scale(sw, sw)
        stopwatch(c, 0, 0, 105, ang, "#2FE0B0")
        c.restore()
        chip(c, CX + 270, 930, "CEPAT", "#2FE0B0", INK, 34, s=sw)


WRINKLES = [(-0.38, -0.2), (-0.15, 0.25), (0.1, -0.05), (0.32, 0.4), (-0.3, 0.55), (0.2, 0.68), (0.4, -0.35),
            (-0.05, 0.55)]


def ill_iron(c, lt):
    li = lt - K_ILL
    a = eo(prog(li, 0, 0.35))
    if a <= 0:
        return
    x, y, s = CX, 790, 255
    draw_shirt(c, x, y, s, "#E4EEFA", collar=True, alpha=a)
    ix = x - 340 + 680 * eio(prog(li, 0.5, 2.4))
    for k, (u, v) in enumerate(WRINKLES):  # creases vanish where the iron has passed
        wx, wy = x + u * s, y + v * s
        gone = clamp((ix - wx + 40) / 80)
        if gone >= 1:
            continue
        pth = skia.Path()
        for q in range(6):
            px_, py_ = wx - 45 + q * 18, wy + (-12 if q % 2 else 12)
            pth.moveTo(px_, py_) if q == 0 else pth.lineTo(px_, py_)
        c.drawPath(pth, P("#8FA3B8", a * (1 - gone), stroke=6))
    for k in range(6):  # moisture droplets
        dx_ = x + [-0.42, 0.38, -0.1, 0.22, -0.3, 0.45][k] * s
        dy_ = y + [0.05, 0.15, 0.7, -0.2, 0.35, 0.55][k] * s
        tw_ = 0.6 + 0.4 * math.sin(lt * 5 + k)
        c.drawPath(drop_path(dx_, dy_, 13), P("#5AA9FF", a * 0.8 * tw_))
    iy = y - 20 + math.sin(li * 9) * 4
    if li > 0.3:
        for k in range(7):  # steam puffs
            ph = (li * 1.4 + k / 7) % 1
            soft_circle(c, ix - 20 + math.sin(k * 2.1) * 30, iy - 110 - ph * 200, 30 + ph * 40, WHITE, 0.45 * (1 - ph))
        draw_iron(c, ix, iy, 120, "#FFB547")
    for k in range(4):
        st = 3.0 + k * 0.25
        sparkle(c, x - 260 + k * 170, y - 200 + (k % 2) * 380, 22, "#FFF4C8", math.sin(math.pi * prog(li, st, 0.8)),
                rot=li * 90)


def burst_angle(li, period=1.6, move=0.7, step=150):
    if li <= 0:
        return 0.0
    n = int(li // period)
    return (n + eio(clamp((li - n * period) / move))) * step


def ill_anti(c, lt):
    li = lt - K_ILL
    a = eo(prog(li, 0, 0.35))
    if a <= 0:
        return
    ang = burst_angle(li - 0.4)
    moving = (li - 0.4) % 1.6 < 0.7 and li > 0.4
    x, y = CX - 40, 800
    if moving:
        rotate_icon(c, x, y + 0.66 * 50, 0.66 * 260, "#C495FF", 0.85 * a, rot=ang * 0.6, width=14)
    draw_dryer(c, x, y, 0.66, ang, "SIAP" if li > 0.2 else "", "#2FE0B0", glow="#C495FF", alpha=a)
    s = pop(lt, K_ILL + 0.5, 0.4)
    if s > 0:  # clock: time passing while nobody unloads
        c.save()
        c.translate(CX + 320, 640)
        c.scale(s, s)
        c.drawCircle(0, 4, 82, P("#000000", 0.35, blur=8))
        c.drawCircle(0, 0, 82, P(WHITE))
        c.drawCircle(0, 0, 70, P("#F1ECFF"))
        for i in range(12):
            q = math.radians(i * 30)
            c.drawLine(math.sin(q) * 56, -math.cos(q) * 56, math.sin(q) * 64, -math.cos(q) * 64, P(INK, stroke=4))
        mh = math.radians(li * 360)
        hh = math.radians(li * 30)
        c.drawLine(0, 0, math.sin(hh) * 34, -math.cos(hh) * 34, P(INK, stroke=9))
        c.drawLine(0, 0, math.sin(mh) * 52, -math.cos(mh) * 52, P("#7B4DDB", stroke=6))
        c.drawCircle(0, 0, 7, P(INK))
        c.restore()
    sh = pop(lt, K_ILL + 1.2, 0.4)
    if sh > 0:  # smooth shirt badge
        c.save()
        c.translate(CX + 320, 900)
        c.scale(sh, sh)
        c.drawCircle(0, 4, 82, P("#000000", 0.35, blur=8))
        c.drawCircle(0, 0, 82, P("#C495FF"))
        draw_shirt(c, 0, 4, 46, WHITE)
        c.restore()
        text(c, "TAK KEDUT", CX + 320, 1010, 30, "#E5D4FF", "black", stroke=6, scale=sh)


ILLS = [ill_cupboard, ill_wearable, ill_iron, ill_anti]


def make_mode(i):
    def scene(c, t):
        lt = t - MODE_T[i]
        mode_header(c, i, lt)
        ILLS[i](c, lt - KK[i]["ill"] + K_ILL)
        meter(c, i, lt)
        bullets(c, i, lt)
    return scene


def s_sum(c, t):
    lt = t - T_SUM
    chip(c, CX, 215, "RINGKASAN", YELLOW, INK, 54, s=pop(lt, 0.05), fnt="anton")
    for i, m in enumerate(MODES):
        s = pop(lt, 0.3 + i * 0.32, 0.42)
        if s <= 0:
            continue
        y = 420 + i * 230
        c.save()
        c.translate(CX, y)
        c.scale(s, s)
        c.translate(-CX, -y)
        rrect(c, L, y - 95 + 10, RT - L, 190, 34, P("#000000", 0.4, blur=12))
        rrect(c, L, y - 95, RT - L, 190, 34, P("#0B1A26", 0.92))
        rrect(c, L, y - 95, 16, 190, 8, P(m["col"]))
        c.drawCircle(L + 110, y, 66, P(m["col"], 0.18))
        mode_icon(c, i, L + 110, y, 44, m["col"], lt)
        nm = m["name"]
        text(c, nm, L + 210, y - 32, min(66, 66 * 420 / tw(nm, 66)), WHITE, "anton", align="l")
        text(c, m["use"], L + 210, y + 38, 34, m["col"], "bold", align="l")
        bx, bw_ = RT - 190, 160
        if m["dry"] is None:
            chip(c, bx + bw_ / 2, y - 32, "+ TAMBAHAN", m["col"], INK, 24)
        else:
            rrect(c, bx, y - 46, bw_, 26, 13, P("#000000", 0.45))
            rrect(c, bx + 3, y - 43, (bw_ - 6) * m["dry"] * eo(prog(lt, 0.5 + i * 0.32, 0.7)), 20, 10, P(m["col"]))
        c.restore()
    na = pop(lt, 1.35, 0.4)
    text(c, "3 TAHAP KERING + 1 ANTI-KEDUT", CX, 1395, 46, YELLOW, "black", stroke=9, shadow=1, scale=na)


def s_cta(c, t):
    lt = t - T_CTA
    text(c, "PILIH IKUT", CX, 300, 140, WHITE, "anton", stroke=16, shadow=1, scale=pop(lt, 0.03))
    text(c, "KEPERLUAN!", CX, 450, 160, YELLOW, "anton", stroke=16, shadow=1, glow=GOLD, scale=pop(lt, 0.77, 0.45))
    d = pop(lt, 0.35, 0.5)
    c.save()
    c.translate(CX, 850)
    c.scale(d, d)
    c.translate(-CX, -850)
    draw_dryer(c, CX, 850, 0.62, lt * 300, "SIAP", glow=TEAL)
    c.restore()
    for k in range(6):
        sparkle(c, CX + math.cos(k * 1.05 + lt) * 270, 860 + math.sin(k * 1.05 + lt) * 260, 20, "#FFF4C8",
                0.5 + 0.5 * math.sin(lt * 4 + k), rot=lt * 60)
    chip(c, CX, 1250, "SAVE VIDEO NI", TEAL, INK, 50, s=pop(lt, 1.55))
    chip(c, CX, 1385, "KOMEN \"DRYER\" UNTUK INFO", WHITE, INK, 44, s=pop(lt, 2.83))


SCENES = [(T_HOOK, T_OVER, s_hook), (T_OVER, T_M1, s_over)] + \
         [(MODE_T[i], (MODE_T + [T_SUM])[i + 1], make_mode(i)) for i in range(4)] + \
         [(T_SUM, T_CTA, s_sum), (T_CTA, DUR + 1, s_cta)]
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
    fade = clamp((DUR - t) / 0.6)
    if fade < 1:
        c.drawRect(skia.Rect.MakeWH(W, H), P("#000000", 1 - fade))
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
    tmp = os.path.join(out_dir, "_dparts")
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
                    os.path.join(out_dir, "_dryer_video_only.mp4")], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", os.path.join(out_dir, "_dryer_video_only.mp4"))


if __name__ == "__main__":
    main()
