"""Remove the black studio background from the washer-dryer photo -> RGBA PNG."""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
a = np.asarray(im).astype(np.int16)
nearblack = a.max(axis=2) < 14
lab, _ = ndimage.label(nearblack)
border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
bg = np.isin(lab, list(border))
fg = ndimage.binary_fill_holes(~bg)
fg = ndimage.binary_opening(fg, iterations=2)
m = Image.fromarray(fg.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
rgba = im.copy()
rgba.putalpha(m)
rgba = rgba.crop(m.getbbox())
rgba = rgba.resize((rgba.width * 2, rgba.height * 2), Image.LANCZOS)
rgba.save(dst)
print("saved", dst, rgba.size)
