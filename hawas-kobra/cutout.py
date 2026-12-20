#!/usr/bin/env python3
"""Cut the (black) bottle out of its light-grey studio background -> RGBA PNG.

    python3 hawas-kobra/cutout.py assets/hawas-kobra-botol.jpg hawas-kobra/botol_cutout.png

Background = light pixels connected to the image border (this also drops the soft floor shadow).
Along the outline, alpha comes from how dark each pixel is, and the grey is unmixed out of the
colour, so the bottle has no light halo when it sits on a dark background.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

src, dst = sys.argv[1], sys.argv[2]
im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
L = im.mean(axis=2)
light = im.min(axis=2) > 185
lab, _ = ndimage.label(light)
border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
bg = np.isin(lab, list(border))
fg = ndimage.binary_fill_holes(~bg)
fg = ndimage.binary_opening(fg, iterations=2)
band = ndimage.binary_dilation(fg, iterations=4) & ~ndimage.binary_erosion(fg, iterations=4)
BG = 238.0
soft = np.clip((BG - L) / (BG - 45.0), 0, 1)
alpha = np.where(band, soft, fg.astype(np.float32))
alpha = ndimage.gaussian_filter(alpha, 0.6)
a3 = np.maximum(alpha, 1e-3)[..., None]
rgb = np.where(band[..., None], (im - (1 - a3) * BG) / a3, im)
rgb = np.clip(rgb, 0, 255)
out = np.dstack([rgb, alpha * 255]).astype(np.uint8)
ys, xs = np.where(alpha > 0.02)
out = out[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
Image.fromarray(out, "RGBA").save(dst)
print("saved", dst, out.shape[1], "x", out.shape[0])
