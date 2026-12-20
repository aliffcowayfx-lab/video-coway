"""Cut the products out of the seller's photos -> RGBA PNGs in build/.

Each photo has a white studio background; we crop a box around one object,
flood-fill the near-white area that touches the box edge and make it transparent.
"""
import os

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "build")
os.makedirs(OUT, exist_ok=True)

# name: (photo, crop box x0, y0, x1, y1, rects inside the box to paint white first)
CUTS = {
    "pump380": ("pump-380w.jpg", (80, 226, 600, 584), [(578, 400, 600, 584)]),
    "pump280": ("pump-280w.jpg", (252, 229, 798, 584), []),
    "pump210": ("pump-210w.jpg", (252, 229, 798, 560), []),
    "head": ("pump-380w.jpg", (572, 425, 800, 584), []),
    "flowswitch": ("pump-380w.jpg", (12, 104, 112, 196), []),
    "joint": ("pump-380w.jpg", (186, 104, 300, 196), []),
    "gasket": ("pump-380w.jpg", (330, 104, 456, 196), []),
}


def cutout(im, scale):
    a = np.asarray(im).astype(np.int16)
    near = (a.min(axis=2) > 222) & (a.max(axis=2) - a.min(axis=2) < 22)
    lab, _ = ndimage.label(near)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(border))
    fg = ndimage.binary_opening(~bg, iterations=1)
    fg = ndimage.binary_fill_holes(fg)
    # keep only sizeable blobs (drops stray specks of text)
    lab2, n = ndimage.label(fg)
    if n > 1:
        sizes = ndimage.sum(fg, lab2, range(1, n + 1))
        keep = [i + 1 for i, s in enumerate(sizes) if s > 0.02 * sizes.max()]
        fg = np.isin(lab2, keep)
    m = Image.fromarray(fg.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(
        ImageFilter.GaussianBlur(0.9))
    rgba = im.copy()
    rgba.putalpha(m)
    rgba = rgba.crop(m.getbbox())
    return rgba.resize((rgba.width * scale, rgba.height * scale), Image.LANCZOS)


for name, (photo, box, white) in CUTS.items():
    src = Image.open(os.path.join(ROOT, "assets", photo)).convert("RGB")
    for r in white:
        src.paste((255, 255, 255), r)
    im = src.crop(box)
    # pad with white so the flood fill can walk around objects touching the box
    pad = Image.new("RGB", (im.width + 8, im.height + 8), (255, 255, 255))
    pad.paste(im, (4, 4))
    out = cutout(pad, 3 if name in ("flowswitch", "joint", "gasket") else 2)
    out.save(os.path.join(OUT, name + ".png"))
    print(name, out.size)
