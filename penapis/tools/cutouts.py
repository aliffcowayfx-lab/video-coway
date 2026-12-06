"""Product photos -> transparent PNG cutouts in assets/ (background removed by flood fill from the border)."""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage


def cut(src, dst, is_bg, scale, hull=False):
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    lab, _ = ndimage.label(is_bg(a))
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    fg = ~np.isin(lab, list(border))
    fg = ndimage.binary_fill_holes(ndimage.binary_opening(fg, iterations=1))
    if hull:  # white product on white: fill the silhouette out to its convex outline
        from scipy.spatial import ConvexHull
        from PIL import ImageDraw
        pts = np.argwhere(fg)[:, ::-1]
        poly = [tuple(map(float, pts[i])) for i in ConvexHull(pts).vertices]
        hm = Image.new("L", im.size, 0); ImageDraw.Draw(hm).polygon(poly, fill=255)
        fg = np.asarray(hm) > 0
    m = Image.fromarray(fg.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(0.8))
    rgba = im.copy(); rgba.putalpha(m)
    rgba = rgba.crop(m.getbbox())
    rgba = rgba.resize((rgba.width * scale, rgba.height * scale), Image.LANCZOS)
    rgba.save(dst); print(dst, rgba.size)


white = lambda a: (a.min(axis=2) > 246)
black = lambda a: (a.max(axis=2) < 22)
cut("assets/putih.jpg", "assets/putih_cut.png", white, 3, hull=True)
cut("assets/neo.jpg", "assets/neo_cut.png", black, 4)
im = Image.open("assets/hitam.png"); print("hitam alpha range", im.getchannel("A").getextrema(), im.size)
im.crop(im.getchannel("A").getbbox()).resize((im.width * 2, im.height * 2), Image.LANCZOS).save("assets/hitam_cut.png")
