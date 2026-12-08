#!/usr/bin/env python3
"""TikTok cover for the washer-dryer video (1080x1920). Key content stays inside the centre 3:4 area
(y 240-1680) that the TikTok profile grid shows.

    python3 video/washer_dryer/wd_thumbnail.py   -> output/thumbnail-washer-dryer.jpg
"""
import os

import numpy as np
import skia
from PIL import Image

import wd_render as R
from wd_render import CX, GOLD, H, ORANGE, RED, TEAL, W, WHITE, YELLOW, P

OUT = os.path.join(R.REPO, "output", "thumbnail-washer-dryer.jpg")


def main():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)],
                                               [R.col("#1D2733"), R.col("#05080C")]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    R.rays(c, CX, 1130, 18, 1400, 7, TEAL, 0.25)
    R.soft_circle(c, CX, 1130, 800, TEAL, 0.4)
    for x, y, sp, ln, al in R.RAIN:
        c.drawLine(x, y, x - ln * 0.18, y - ln, P("#BFD8EA", al * 0.8, stroke=3))

    R.draw_washer(c, 690, 1160, 760, glow=TEAL, glow_a=0.55, spin=1.3)
    R.shirt(c, 250, 1020, 0.75, WHITE, rot=-8, wet=1.0, t=0.4)

    # badges
    c.save()
    c.translate(CX, 330)
    c.rotate(-4)
    R.rrect(c, -260, -50, 520, 100, 18, P(RED))
    R.text(c, "MUSIM HUJAN", 0, 0, 64, WHITE, "anton")
    c.restore()
    R.text(c, "BAJU SEKOLAH", CX, 480, 118, WHITE, "anton", stroke=14, shadow=1)
    R.text(c, "TAK KERING?", CX, 630, 168, YELLOW, "anton", stroke=16, shadow=1, glow=GOLD)

    R.kg_badge(c, 210, 1390, 0.62, "12", "BASUH", YELLOW, 0.3, 0)
    R.kg_badge(c, 870, 1450, 0.55, "9", "KERING", ORANGE, 0.3, 0)

    R.rrect(c, CX - 450, 1600, 900, 104, 52, P("#000000", 0.45, blur=10))
    R.rrect(c, CX - 450, 1595, 900, 104, 52, P(TEAL))
    R.text(c, "SATU MESIN. TAK PAYAH SIDAI.", CX, 1647, 48, WHITE, "black")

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
