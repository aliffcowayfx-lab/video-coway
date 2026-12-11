#!/usr/bin/env python3
"""Designed TikTok cover for the whiteboard video -> output/thumbnail-brand-o-vs-coway.jpg
Key text sits inside the 3:4 profile-grid crop (y 240..1680)."""
import math
import os
import sys

import numpy as np
import skia
from PIL import Image as PILImage

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import icons as I  # noqa: E402
import timeline as TL  # noqa: E402
from engine import star, wobble  # noqa: E402
from gfx import GREEN, INK, NAVY, ORANGE, RED, WHITE, P, col, draw_hand, rrect, text, tw  # noqa: E402

W, H = 1080, 1920
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


def photo(c, img, x, y, h, rot, glow=None):
    w = img.width() * h / img.height()
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    if glow:
        gp = skia.Paint(AntiAlias=True)
        gp.setShader(skia.GradientShader.MakeRadial(skia.Point(0, 0), h * 0.9, [col(glow, 0.7), col(glow, 0)]))
        c.drawCircle(0, 0, h * 0.9, gp)
    pad, bot = 26, 80
    rrect(c, -w / 2 - pad + 10, -h / 2 - pad + 16, w + 2 * pad, h + pad + bot, 12, P("#2B1B3D", 0.28, blur=18))
    rrect(c, -w / 2 - pad, -h / 2 - pad, w + 2 * pad, h + pad + bot, 12, P(WHITE))
    rrect(c, -w / 2, -h / 2, w, h, 4, P("#F3F1F6"))
    c.drawImageRect(img, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), SAMP)
    c.save()
    c.translate(0, -h / 2 - 26)
    c.rotate(4)
    rrect(c, -80, -22, 160, 44, 3, P("#FFE27A", 0.85))
    c.restore()
    c.restore()


def main():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    c = surf.getCanvas()
    # bright diagonal gradient (peach -> lilac -> mint) with the board's dot grid
    bg = skia.Paint()
    bg.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(0, 0), skia.Point(W, H)], [col("#FFD2B8"), col("#F6C9E6"), col("#D8CCFF"), col("#BFF0DA")],
        [0, 0.35, 0.65, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), bg)
    for yy in range(0, H, 46):
        for xx in range(0, W, 46):
            c.drawCircle(xx + 23, yy + 23, 2.4, P("#2B2350", 0.14))
    rng = np.random.default_rng(5)
    for _ in range(26):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        if 200 < x < 880 and (230 < y < 740 or 1620 < y < 1760):
            continue
        star(c, x, y, rng.uniform(12, 26), "#7B5BC9", 0.35, rot=rng.uniform(0, 90))

    text(c, "kerusi urut:", 540, 300, 76, NAVY, "hand")
    text(c, "BELI TUNAI", 540, 420, 128, RED, "brush")
    text(c, "atau", 540, 520, 64, INK, "hand")
    text(c, "SEWA BELI?", 540, 625, 128, GREEN, "brush")
    # marker underline
    c.drawPath(wobble(skia.Path().moveTo(250, 700).quadTo(540, 725, 840, 692), 1.5, 3), P(GREEN, 1, stroke=12))

    photo(c, TL.IMG_BRANDO, 285, 1020, 330, -6)
    photo(c, TL.IMG_COWAY, 795, 1010, 350, 5, glow="#9CFFC9")
    text(c, "BRAND O", 285, 1270, 66, RED, "brush")
    text(c, "COWAY", 795, 1270, 66, GREEN, "brush")
    # VS badge
    vs = I.starburst(540, 1000, 110, 12)
    c.drawPath(vs, P("#FFE45C"))
    c.drawPath(wobble(vs, 1.2, 9), P(ORANGE, 1, stroke=8))
    text(c, "VS", 540, 1004, 96, RED, "brush")

    # price strip
    rrect(c, 90, 1380, 900, 190, 40, P("#2A1B4A", 0.25, blur=16))
    rrect(c, 90, 1370, 900, 190, 40, P(WHITE))
    text(c, "RM3,000 - RM7,000", 540, 1425, 64, RED, "brush")
    text(c, "vs  bayar bulanan dari RM112", 540, 1510, 56, NAVY, "hand")

    text(c, "JOM KIRA JUJUR!", 540, 1690, 92, "#6B3FC4", "brush", stroke=14, stroke_col=WHITE)
    draw_hand(c, 880, 1720, "#6B3FC4", scale=0.5, lift=0.3)
    surf.flushAndSubmit()
    out = os.path.join(REPO, "output", "thumbnail-brand-o-vs-coway.jpg")
    PILImage.fromarray(buf[..., :3].copy()).save(out, quality=92)
    print("thumbnail ->", out)


if __name__ == "__main__":
    main()
