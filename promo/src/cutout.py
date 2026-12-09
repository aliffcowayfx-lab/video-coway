#!/usr/bin/env python3
"""Cut every product photo out of its background -> trimmed RGBA PNGs in promo/cutouts/.

PNGs that already have transparency are trimmed; JPGs on a black studio background get the
black flood-filled away from the image border (so dark parts inside the product stay)."""
import os
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "assets")
DST = os.path.join(HERE, "..", "cutouts")
FILES = {
    "penapis-air": "penapis-air.png", "penapis-udara": "penapis-udara.png",
    "penapis-udara-lama": "penapis-udara-lama.png", "washer-dryer": "washer-dryer.png",
    "massage-chair": "massage-chair.png", "peti-ais": "peti-ais.jpg", "aircond": "aircond.jpg",
    "set-tilam": "set-tilam.jpg", "outdoor-filter": "outdoor-filter.jpg",
}
MAXH = 1100  # longest side after resize

os.makedirs(DST, exist_ok=True)
for name, fn in FILES.items():
    im = Image.open(os.path.join(SRC, fn))
    if im.mode == "RGBA" and np.asarray(im)[..., 3].min() < 10:
        rgba = im
    else:
        rgb = im.convert("RGB")
        a = np.asarray(rgb).astype(np.int16)
        dark = a.max(axis=2) < 17
        lab, _ = ndimage.label(dark)
        border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        bg = np.isin(lab, list(border))
        fg = ndimage.binary_fill_holes(~bg)
        fg = ndimage.binary_opening(fg, iterations=2)
        lab2, n = ndimage.label(fg)  # keep only sizeable pieces (drop JPEG specks)
        if n > 1:
            sizes = ndimage.sum(fg, lab2, range(1, n + 1))
            fg = np.isin(lab2, [i + 1 for i, s in enumerate(sizes) if s > 0.002 * fg.size])
        m = Image.fromarray(fg.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(
            ImageFilter.GaussianBlur(1.0))
        rgba = rgb.copy()
        rgba.putalpha(m)
    rgba = rgba.crop(rgba.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox())
    s = MAXH / max(rgba.size)
    rgba = rgba.resize((round(rgba.width * s), round(rgba.height * s)), Image.LANCZOS)
    rgba.save(os.path.join(DST, name + ".png"), optimize=True)
    print(f"{name:20s} {rgba.size}")
