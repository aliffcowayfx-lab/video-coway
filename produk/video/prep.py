#!/usr/bin/env python3
"""Turn each product PNG into a trimmed RGBA cutout plus a sticker silhouette
(dilated alpha) used for the white comic outline.

    python3 video/prep.py   -> video/_stickers/<name>.png, <name>_sil.png
"""
import glob
import os

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "assets", "produk")
DST = os.path.join(HERE, "_stickers")
MAXD, PAD, OUTLINE = 900, 40, 16

os.makedirs(DST, exist_ok=True)
for f in sorted(glob.glob(os.path.join(SRC, "*.png"))):
    name = os.path.splitext(os.path.basename(f))[0]
    im = Image.open(f).convert("RGBA")
    a = np.asarray(im)[..., 3]
    if a.min() == 255:  # opaque: key out the white studio background
        rgb = np.asarray(im)[..., :3].astype(int)
        a = np.where((rgb.min(2) > 235), 0, 255).astype(np.uint8)
        im.putalpha(Image.fromarray(a))
    im = im.crop(Image.fromarray(np.where(np.asarray(im)[..., 3] > 12, 255, 0).astype(np.uint8)).getbbox())
    k = MAXD / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    canvas = Image.new("RGBA", (im.width + 2 * PAD, im.height + 2 * PAD), (0, 0, 0, 0))
    canvas.paste(im, (PAD, PAD))
    al = canvas.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    sil = al.filter(ImageFilter.MaxFilter(2 * OUTLINE + 1)).filter(ImageFilter.GaussianBlur(1.5))
    white = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    white.putalpha(sil)
    canvas.save(os.path.join(DST, f"{name}.png"))
    white.save(os.path.join(DST, f"{name}_sil.png"))
    print(name, canvas.size)
