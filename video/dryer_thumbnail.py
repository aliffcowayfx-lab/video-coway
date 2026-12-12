#!/usr/bin/env python3
"""TikTok cover for the dryer-modes video (1080x1920). Key content stays inside the centre 3:4 area
(y 240-1680) that the TikTok profile grid shows.

    python3 video/dryer_thumbnail.py   -> output/dryer-thumbnail-tiktok.jpg
"""
import math
import os

import numpy as np
import skia
from PIL import Image

import dryer_render as D
from render import CX, GOLD, INK, RED, WHITE, YELLOW, H, P, W, col, rays, rrect, soft_circle, sparkle, text, tw

OUT = os.path.join(D.REPO, "output", "dryer-thumbnail-tiktok.jpg")


def main():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)],
                                               [col("#11407A"), col("#030B16")]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    rays(c, CX, 1130, 20, 1400, 4, "#9FD4FF", 0.22)
    soft_circle(c, CX, 1130, 800, "#4DB2FF", 0.42)
    rng = np.random.default_rng(3)
    for _ in range(22):
        sparkle(c, rng.uniform(60, 1020), rng.uniform(780, 1560), rng.uniform(8, 18), "#E8F6FF",
                rng.uniform(0.3, 0.8), rot=rng.uniform(0, 90))

    # dryer in the middle, the four modes around it
    D.draw_dryer(c, CX, 1150, 0.78, 25, "4 MOD", YELLOW, glow="#4DB2FF")
    spots = [(190, 900), (890, 900), (190, 1390), (890, 1390)]
    for i, (m, (x, y)) in enumerate(zip(D.MODES, spots)):
        c.drawCircle(x, y + 8, 128, P("#000000", 0.45, blur=14))
        c.drawCircle(x, y, 128, P(INK))
        c.drawCircle(x, y, 128, P(m["col"], stroke=11))
        D.mode_icon(c, i, x, y - 18, 58, m["col"], 0.3)
        nm = m["name"].replace("ANTI-WRINKLE", "ANTI-KEDUT")
        sz = min(44, 44 * 220 / tw(nm, 44))
        rrect(c, x - 125, y + 70, 250, 62, 31, P(m["col"]))
        text(c, nm, x, y + 101, sz, INK, "anton")

    # badge + headline
    c.save()
    c.translate(CX, 330)
    c.rotate(-4)
    rrect(c, -250, -50, 500, 100, 18, P(RED))
    text(c, "JANGAN SALAH PILIH", 0, 0, 56, WHITE, "anton")
    c.restore()
    text(c, "DRYER COWAY", CX, 480, 120, WHITE, "anton", stroke=14, shadow=1)
    text(c, "ADA 4 MOD!", CX, 640, 176, YELLOW, "anton", stroke=18, shadow=1, glow=GOLD)

    # bottom strip
    rrect(c, CX - 450, 1560, 900, 104, 52, P("#000000", 0.45, blur=10))
    rrect(c, CX - 450, 1555, 900, 104, 52, P(D.TEAL))
    text(c, "KORANG GUNA YANG MANA?", CX, 1607, 50, INK, "black")

    v = skia.Paint()
    v.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.5), H * 0.75,
                                               [col("#000000", 0), col("#000000", 0), col("#000000", 0.5)],
                                               [0, 0.6, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), v)
    surf.flushAndSubmit()
    Image.fromarray(buf[..., :3].copy()).save(OUT, quality=95)
    print("thumbnail ->", OUT)


if __name__ == "__main__":
    main()
