"""Remove the white studio background from the product photo -> RGBA PNG."""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
a = np.asarray(im).astype(np.int16)
nearwhite = (a.min(axis=2) > 228) & (a.max(axis=2) - a.min(axis=2) < 18)
lab, _ = ndimage.label(nearwhite)
border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
bg = np.isin(lab, list(border))
alpha = (~bg).astype(np.uint8) * 255
alpha = ndimage.binary_opening(alpha > 0, iterations=1).astype(np.uint8) * 255
m = Image.fromarray(alpha).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
rgba = im.copy()
rgba.putalpha(m)
bbox = m.getbbox()
rgba = rgba.crop(bbox)
scale = 2
rgba = rgba.resize((rgba.width * scale, rgba.height * scale), Image.LANCZOS)
rgba.save(dst)
print("saved", dst, rgba.size)
