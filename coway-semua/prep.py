#!/usr/bin/env python3
"""Cut the product photos out of their backgrounds -> build/<name>.png (RGBA, trimmed).

Most product PNGs already have transparency; the washer-dryer photo sits on black,
so its background is removed by flood-filling the dark pixels connected to the border.
"""
import os

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "assets")
OUT = os.path.join(HERE, "build")
os.makedirs(OUT, exist_ok=True)

PRODUCTS = ["penapis-air", "penapis-udara", "massage-chair", "peti-sejuk",
            "washer-dryer", "aircond", "set-tilam", "outdoor-filter"]
MAXDIM = 1000


def remove_dark_bg(im):
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    dark = a.max(axis=2) < 16
    lab, _ = ndimage.label(dark)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(border))
    fg = ndimage.binary_fill_holes(~bg)
    fg = ndimage.binary_opening(fg, iterations=2)
    # keep the biggest blob (the machine) plus anything big touching it (feet)
    lab, n = ndimage.label(fg)
    sizes = ndimage.sum(fg, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 400])
    m = Image.fromarray(keep.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(
        ImageFilter.GaussianBlur(1.0))
    rgba = im.convert("RGB")
    rgba.putalpha(m)
    return rgba


for name in PRODUCTS:
    path = next(os.path.join(SRC, name + e) for e in (".png", ".jpg") if os.path.exists(os.path.join(SRC, name + e)))
    im = Image.open(path)
    if name == "washer-dryer":
        im = remove_dark_bg(im)
    else:
        im = im.convert("RGBA")
    a = np.asarray(im)[..., 3]
    ys, xs = np.where(a > 8)
    im = im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    s = MAXDIM / max(im.size)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    im.save(os.path.join(OUT, name + ".png"))
    print(name, im.size)
