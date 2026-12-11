"""Cut Epy out of the white background: flood-fill near-white pixels from the image border."""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

src, dst = sys.argv[1], sys.argv[2]
im = np.asarray(Image.open(src).convert("RGB")).astype(np.int16)
white = (im.min(axis=2) > 225) & ((im.max(axis=2) - im.min(axis=2)) < 30)
lab, _ = ndimage.label(white)
border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
bg = np.isin(lab, border[border > 0])
fg = ~bg
fg = ndimage.binary_fill_holes(fg)          # keep white highlights inside the figure
# remove tiny specks
lab2, n = ndimage.label(fg)
sizes = ndimage.sum(fg, lab2, range(1, n + 1))
keep = np.isin(lab2, 1 + np.where(sizes > 400)[0])
a = Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
out = Image.open(src).convert("RGBA")
out.putalpha(a)
out.save(dst, optimize=True)
print(out.size, n, sorted(sizes)[-5:])
