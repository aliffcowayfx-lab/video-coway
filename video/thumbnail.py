#!/usr/bin/env python3
"""TikTok cover image (1080x1920). Key content stays inside the centre 3:4 area
(y 240-1680) that the TikTok profile grid shows.

    python3 video/thumbnail.py   -> output/thumbnail-tiktok.jpg
"""
import math
import os

import numpy as np
import skia
from PIL import Image

import render as R
from render import CX, GOLD, INK, PINK, RED, WHITE, YELLOW, P, H, W

OUT = os.path.join(R.REPO, "output", "thumbnail-tiktok.jpg")


def main():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)],
                                               [R.col("#4A2A10"), R.col("#120803")]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    R.rays(c, CX, 1100, 18, 1400, 7, "#FFE2A0", 0.30)
    R.soft_circle(c, CX, 1100, 820, "#FFC870", 0.45)
    rng = np.random.default_rng(2)
    for _ in range(26):
        R.sparkle(c, rng.uniform(60, 1020), rng.uniform(560, 1500), rng.uniform(8, 20), "#FFF1C2",
                  rng.uniform(0.35, 0.9), rot=rng.uniform(0, 90))

    # product, centre
    R.draw_chair(c, CX, 1130, 620, glow="#FFD88A", glow_a=0.55)

    # reaction faces: smiling father (left), crying son (right)
    for x, y, old in ((215, 1330, True), (865, 1330, False)):
        c.drawCircle(x, y, 178, P(WHITE))
        c.drawCircle(x, y, 178, P(YELLOW if old else "#8FD3FF", stroke=12))
        if old:
            R.face(c, x, y + 8, 140, True, 1.0, 1.0, 0, 0.0)
        else:
            R.face(c, x, y + 8, 140, False, 1.0, 0, 1.0, 0.12, sad=1.0)
    for i, (hx, hy, s) in enumerate(((150, 1110, 46), (285, 1090, 34), (95, 1200, 28))):
        c.drawPath(R.heart_path(hx, hy, s), P(PINK))
    R.text(c, "AYAH", 215, 1540, 62, YELLOW, "anton", stroke=10, shadow=1)
    R.text(c, "ABANG", 865, 1540, 62, "#8FD3FF", "anton", stroke=10, shadow=1)

    # badge
    c.save()
    c.translate(CX, 330)
    c.rotate(-4)
    R.rrect(c, -230, -50, 460, 100, 18, P(RED))
    R.text(c, "KISAH BENAR", 0, 0, 64, WHITE, "anton")
    c.restore()
    # headline
    R.text(c, "AYAH DIA SENYUM,", CX, 470, 104, WHITE, "anton", stroke=14, shadow=1)
    R.text(c, "ABANG NI", CX, 600, 150, YELLOW, "anton", stroke=16, shadow=1, glow=GOLD)
    R.text(c, "MENANGIS...", CX, 745, 150, YELLOW, "anton", stroke=16, shadow=1, glow=GOLD)

    # bottom strip (below the grid crop it is a bonus, the key words are above)
    R.rrect(c, CX - 450, 1600, 900, 104, 52, P("#000000", 0.45, blur=10))
    R.rrect(c, CX - 450, 1595, 900, 104, 52, P(R.TEAL))
    R.text(c, "BUKAN BELI KERUSI. BELI MASA.", CX, 1647, 46, WHITE, "black")

    v = skia.Paint()
    v.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.48), H * 0.75,
                                               [R.col("#000000", 0), R.col("#000000", 0), R.col("#000000", 0.55)],
                                               [0, 0.6, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), v)
    surf.flushAndSubmit()
    Image.fromarray(buf[..., :3].copy()).save(OUT, quality=95)
    print("thumbnail ->", OUT)


if __name__ == "__main__":
    main()
