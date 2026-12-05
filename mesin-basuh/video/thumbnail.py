#!/usr/bin/env python3
"""TikTok cover image (1080x1920). Key content stays inside the centre 3:4 area
(y 240-1680) that the TikTok profile grid shows.

    python3 video/thumbnail.py   -> output/thumbnail-tiktok.jpg
"""
import os

import numpy as np
import skia
from PIL import Image

import render as R
from render import CX, GOLD, H, INK, PINK, W, WHITE, YELLOW, P

OUT = os.path.join(R.PROJ, "output", "thumbnail-tiktok.jpg")


def main():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)],
                                               [R.col("#4A1830"), R.col("#12050C")]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    R.rays(c, CX, 1050, 20, 1400, 6, "#FFC0D0", 0.28)
    R.soft_circle(c, CX, 1050, 800, "#FF9DB5", 0.4)
    rng = np.random.default_rng(3)
    for _ in range(22):
        R.sparkle(c, rng.uniform(60, 1020), rng.uniform(560, 1500), rng.uniform(8, 20), "#FFF1C2",
                  rng.uniform(0.35, 0.9), rot=rng.uniform(0, 90))

    # product on the right, happy Mak on the left
    R.washer(c, 760, 1120, 640, "side", glow="#5FF0E0", glow_a=0.45)
    c.save()
    R.mak_bust(c, 330, 1010, 170, smile=1.0, closed=1.0, open_=0.45, tears=0.5, t=0.3)
    c.restore()
    for hx_, hy, s in ((150, 760, 40), (520, 700, 30), (980, 760, 34)):
        R.heart(c, hx_, hy, s, PINK, 1, glow=True)

    # headline
    R.text(c, "HADIAH", CX, 350, 190, WHITE, "anton", stroke=16, shadow=1, glow=PINK)
    R.text(c, "UNTUK MAK", CX, 540, 175, YELLOW, "anton", stroke=16, shadow=1, glow=GOLD)
    R.pill(c, CX, 1580, 820, 130, YELLOW)
    R.text(c, "MESIN BASUH & PENGERING COWAY", CX, 1580, 54, INK, "anton")

    surf.flushAndSubmit()
    Image.fromarray(buf[..., :3].copy()).save(OUT, quality=92)
    print("cover ->", OUT)


if __name__ == "__main__":
    main()
