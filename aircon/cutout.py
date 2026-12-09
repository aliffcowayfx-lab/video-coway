#!/usr/bin/env python3
"""Product photos -> tightly cropped RGBA cutouts.

    python3 aircon/cutout.py   -> aircon/unit_white.png, aircon/unit_black.png
The white unit sits on a white studio background, so the background is the near-pure-white
region connected to the image border (the unit's own face is a slightly darker grey-white).
"""
import os

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))


def crop(rgba, pad=6):
    ys, xs = np.nonzero(rgba[..., 3] > 8)
    return rgba[max(0, ys.min() - pad):ys.max() + pad, max(0, xs.min() - pad):xs.max() + pad]


def white_unit(src, dst):
    a = np.asarray(Image.open(src).convert("RGB")).astype(np.int16)
    bg = (a.min(axis=2) >= 250)
    lab, _ = ndimage.label(bg)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    mask = ~np.isin(lab, list(border))
    mask = ndimage.binary_fill_holes(ndimage.binary_opening(mask, iterations=2))
    m = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(
        ImageFilter.GaussianBlur(1.2))
    rgba = np.dstack([a.astype(np.uint8), np.asarray(m)])
    Image.fromarray(crop(rgba)).save(dst)


def black_unit(src, dst):
    rgba = np.asarray(Image.open(src).convert("RGBA")).copy()
    Image.fromarray(crop(rgba)).save(dst)


if __name__ == "__main__":
    white_unit(os.path.join(HERE, "assets", "aircon-putih.jpg"), os.path.join(HERE, "unit_white.png"))
    black_unit(os.path.join(HERE, "assets", "aircon-hitam.png"), os.path.join(HERE, "unit_black.png"))
    print("cutouts -> aircon/unit_white.png, aircon/unit_black.png")
