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
from render import CX, GOLD, GREEN, ICE, INK, RED, TEAL, WHITE, YELLOW, P, H, W

OUT = os.path.join(R.REPO, "output", "thumbnail-tiktok.jpg")


def main():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)],
                                               [R.col("#0B4A5E"), R.col("#01131C")]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    R.rays(c, CX, 1080, 20, 1400, 7, ICE, 0.30)
    R.soft_circle(c, CX, 1080, 820, TEAL, 0.45)
    rng = np.random.default_rng(2)
    for _ in range(24):
        R.sparkle(c, rng.uniform(60, 1020), rng.uniform(600, 1500), rng.uniform(8, 20), WHITE,
                  rng.uniform(0.3, 0.85), rot=rng.uniform(0, 90))

    R.draw_fridge(c, CX - 40, 1110, 820, glow=ICE, glow_a=0.5)

    # 715L badge
    c.save()
    c.translate(800, 820)
    c.rotate(12)
    c.drawCircle(0, 10, 170, P("#000000", 0.4, blur=16))
    R.burst(c, 0, 0, 175, 18, RED, rot=5)
    c.drawCircle(0, 0, 138, P(WHITE, 0.9, stroke=5))
    R.text(c, "715", 0, -18, 118, WHITE, "anton")
    R.text(c, "LITER", 0, 72, 46, YELLOW, "black")
    c.restore()

    R.sticker(c, 250, 1000, "JIMAT TENAGA", GREEN, INK, 1.0, rot=-8, size=56, icon="coin")
    R.sticker(c, 790, 1330, "PENYAH BAU 98.4%", TEAL, INK, 1.0, rot=6, size=50)

    # headline
    R.text(c, "PETI SEJUK BESAR", CX, 330, 104, WHITE, "anton", stroke=14, shadow=1)
    R.text(c, "TAPI JIMAT?", CX, 480, 170, YELLOW, "anton", stroke=16, shadow=1, glow=GOLD)

    # bottom strip
    R.rrect(c, CX - 450, 1600, 900, 104, 52, P("#000000", 0.45, blur=10))
    R.rrect(c, CX - 450, 1595, 900, 104, 52, P(YELLOW))
    R.text(c, "COWAY SIDE-BY-SIDE 715L", CX, 1647, 54, INK, "anton")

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
