"""Cut the washing machine out of a product photo (plain black or light studio background) -> RGBA PNG.

    python3 cutout.py in.jpg out.png dark|light
"""
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

src, dst, kind = sys.argv[1], sys.argv[2], sys.argv[3]
im = Image.open(src).convert("RGB")
a = np.asarray(im).astype(np.int16)
sat = a.max(axis=2) - a.min(axis=2)
if kind == "dark":
    bgish = a.max(axis=2) < 16
else:
    bgish = (a.min(axis=2) > 175) & (sat < 22)
lab, _ = ndimage.label(bgish)
border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
fg = ~np.isin(lab, list(border))
fg = ndimage.binary_opening(fg, iterations=2)
lab2, n = ndimage.label(fg)  # keep the biggest blob (the machine) + anything touching it
if n > 1:
    sizes = ndimage.sum(fg, lab2, range(1, n + 1))
    fg = lab2 == (1 + int(np.argmax(sizes)))
fg = ndimage.binary_fill_holes(fg)
m = Image.fromarray(fg.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
rgba = im.copy()
rgba.putalpha(m)
rgba = rgba.crop(m.getbbox())
rgba.save(dst)
print("saved", dst, rgba.size)
