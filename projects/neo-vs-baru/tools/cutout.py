#!/usr/bin/env python3
"""Cut the two product photos off their black backgrounds -> public/neo.png, public/coway-baru.png"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cut(src, dst, scale):
    im = Image.open(os.path.join(ROOT, "assets", src)).convert("RGB")
    w, h = im.size
    dark = np.asarray(im.convert("L")) < 40
    probe = Image.fromarray(np.where(dark, 255, 0).astype(np.uint8)).convert("RGB")
    for xy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1)]:
        if probe.getpixel(xy) == (255, 255, 255):
            ImageDraw.floodfill(probe, xy, (255, 0, 0))   # dark AND connected to the border = background
    p = np.asarray(probe)
    bg = (p[..., 0] == 255) & (p[..., 1] == 0)
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8))
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    out = im.copy(); out.putalpha(alpha)
    out = out.crop(alpha.getbbox())
    out = out.resize((out.width * scale, out.height * scale), Image.LANCZOS)
    out = out.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    out.save(os.path.join(ROOT, "public", dst)); print(dst, out.size)


cut("neo.jpg", "neo.png", 3)
cut("coway-baru.jpg", "coway-baru.png", 2)
