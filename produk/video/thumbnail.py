#!/usr/bin/env python3
"""TikTok cover (1080x1920): all products + "RM20" burst, key content inside the 3:4 grid crop.

    python3 video/thumbnail.py   -> output/thumbnail-tiktok.jpg
"""
import math
import os

import numpy as np
import skia
from PIL import Image

import render as R
from render import CX, INK, WHITE, YEL, CYN, MAG, RED, H, W


def main():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    c.drawImageRect(R.PAPERS[0], skia.Rect.MakeWH(W, H), R.SAMP)
    c.drawImage(R.HALFTONES[0], 0, 0, R.SAMP, R.tint(INK, 0.18))
    R.brush(c, [(-80, 600), (CX, 540), (W + 80, 580)], 330, CYN, seed=3)
    R.ctext(c, "SEMUA PRODUK", CX, 450, 130, WHITE, rot=-4, stroke=16, stroke_col=INK, rgb=5)
    R.ctext(c, "COWAY", CX, 610, 170, INK, rot=-3, stroke=16, stroke_col=WHITE, dots=True, rgb=6)
    names = R.GRID
    for j, name in enumerate(names):
        ang = -math.pi / 2 + j * 2 * math.pi / len(names)
        R.product(c, name, CX + math.cos(ang) * 390, 1080 + math.sin(ang) * 330, 230,
                  rot=(j % 3 - 1) * 6, wmax=250)
    R.splat(c, CX, 1080, 300, MAG, seed=5)
    R.burst(c, CX, 1080, 270, YEL, seed=2, rot=10, n=15)
    R.ctext(c, "CUMA", CX - 120, 960, 80, WHITE, rot=-10, stroke=12, stroke_col=INK)
    R.ctext(c, "RM20", CX, 1090, 210, RED, rot=-6, stroke=16, stroke_col=WHITE, dots=True, rgb=8)
    R.ctext(c, "JE!", CX + 200, 1230, 110, INK, rot=10, stroke=12, stroke_col=WHITE)
    R.label(c, "PROMO BULAN NI SAHAJA", CX, 1530, 10, 0, 80, INK, YEL, seed=9, rot=-2)
    surf.flushAndSubmit()
    out = os.path.join(R.REPO, "output", "thumbnail-tiktok.jpg")
    Image.fromarray(buf[..., :3].copy()).save(out, quality=92)
    print("thumbnail ->", out)


if __name__ == "__main__":
    main()
