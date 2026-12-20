"""Cut the box and the bottle out of the white studio photo -> two RGBA PNGs."""
import os
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "assets", "kaaf-box-bottle.png")


def cut(rgb, out, scale=3):
    a = rgb.astype(np.int16)
    nearwhite = (a.min(axis=2) > 238) & (a.max(axis=2) - a.min(axis=2) < 10)
    lab, _ = ndimage.label(nearwhite)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(border))
    fg = ndimage.binary_fill_holes(~bg)
    fg = ndimage.binary_opening(fg, iterations=1)
    m = Image.fromarray(fg.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(0.8))
    im = Image.fromarray(rgb.astype(np.uint8))
    im.putalpha(m)
    im = im.crop(m.getbbox())
    im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
    im.save(out)
    print("saved", out, im.size)


rgb = np.asarray(Image.open(SRC).convert("RGB"))
cut(rgb[:, :318], os.path.join(HERE, "box.png"))
cut(rgb[:, 318:], os.path.join(HERE, "bottle.png"))
