#!/usr/bin/env python3
"""TikTok cover for the washer dryer video (1080x1920). Key content stays inside the centre 3:4 area
(y 240-1680) that the TikTok profile grid shows.

    python3 video/washer_thumbnail.py   -> output/washer-dryer-thumbnail-tiktok.jpg
"""
import math
import os

import numpy as np
import skia
from PIL import Image

import washer as WD
from render import CX, GOLD, H, INK, RED, TEAL, W, WHITE, YELLOW, P, col, rays, rrect, soft_circle, text

OUT = os.path.join(WD.REPO, "output", "washer-dryer-thumbnail-tiktok.jpg")


def main():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)],
                                               [col("#0A3F66"), col("#020A16")]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    rays(c, CX, 1150, 20, 1400, 5, WD.BLUE, 0.28)
    soft_circle(c, CX, 1150, 800, WD.BLUE, 0.4)
    rng = np.random.default_rng(4)
    for _ in range(26):
        x, y, r = rng.uniform(40, 1040), rng.uniform(200, 1800), rng.uniform(12, 44)
        c.drawCircle(x, y, r, P(WHITE, 0.06))
        c.drawCircle(x, y, r, P(WHITE, 0.3, stroke=3))
        c.drawCircle(x - r * 0.35, y - r * 0.35, r * 0.2, P(WHITE, 0.45))

    # calculator (left, behind) and washer (right, front)
    c.save()
    c.translate(300, 1180)
    c.rotate(-8)
    WD.calculator(c, 0, 0, 0.78, "RM144", RED)
    c.restore()
    soft_circle(c, 720, 1180, 420, TEAL, 0.5)
    WD.washer(c, 720, 1200, 0.78, 1.3)
    for i in range(9):
        a = -math.pi / 2 + (i - 4) * 0.32
        WD.R.coin(c, 300 + math.cos(a) * 380, 1180 + math.sin(a) * 300, 34, rot=i)

    # badge + headline
    c.save()
    c.translate(CX, 300)
    c.rotate(-4)
    rrect(c, -250, -50, 500, 100, 18, P(RED))
    text(c, "MAK AYAH ANAK RAMAI", 0, 0, 52, WHITE, "anton")
    c.restore()
    text(c, "SEBULAN HABIS", CX, 450, 110, WHITE, "anton", stroke=14, shadow=1)
    text(c, "RM144", CX, 610, 200, YELLOW, "anton", stroke=18, shadow=1, glow=GOLD)
    text(c, "KAT DOBI?!", CX, 775, 130, WHITE, "anton", stroke=14, shadow=1)

    # RM89 sticker
    c.save()
    c.translate(880, 880)
    c.rotate(10)
    WD.starburst(c, 0, 6, 135, 18, "#000000")
    WD.starburst(c, 0, 0, 135, 18, RED)
    text(c, "RM89", 0, -18, 92, WHITE, "anton")
    text(c, "SEBULAN", 0, 48, 34, YELLOW, "black")
    c.restore()

    rrect(c, CX - 420, 1600, 840, 104, 52, P("#000000", 0.45, blur=10))
    rrect(c, CX - 420, 1595, 840, 104, 52, P(TEAL))
    text(c, "JOM KIRA, MANA LAGI JIMAT?", CX, 1647, 48, WHITE, "black")

    v = skia.Paint()
    v.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.48), H * 0.75,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.5)],
                                               [0, 0.6, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), v)
    surf.flushAndSubmit()
    Image.fromarray(buf[..., :3].copy()).save(OUT, quality=95)
    print("thumbnail ->", OUT)


if __name__ == "__main__":
    main()
