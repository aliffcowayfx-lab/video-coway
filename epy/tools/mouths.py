"""Draw lip-sync mouth patches (half / open / wide) that sit over Epy's closed smile.
Each patch is a PNG of the box X0,Y0..X1,Y1 in original-image pixels."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
X0, Y0, X1, Y1 = 510, 585, 790, 735
S = 4                                   # supersample
W, H = (X1 - X0) * S, (Y1 - Y0) * S
CX, CY = (648 - X0) * S, (646 - Y0) * S  # mouth centre
TILT = -9                               # degrees (right corner higher)
SKIN = (253, 209, 176)
src = Image.open(SRC).convert("RGB")

def rot(pts):
    a = math.radians(TILT)
    return [(CX + x * math.cos(a) - y * math.sin(a), CY + x * math.sin(a) + y * math.cos(a)) for x, y in pts]

def curve(x0, x1, ytop, sag, n=60):
    return [(x0 + (x1 - x0) * i / n, ytop + sag * math.sin(math.pi * i / n)) for i in range(n + 1)]

def patch(h, w=150, teeth=0.32, name=""):
    # skin cover: original crop, with lips area painted over in skin tone (feathered)
    base = src.crop((X0, Y0, X1, Y1)).resize((W, H), Image.LANCZOS).convert("RGBA")
    cover = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(cover)
    d.ellipse([CX - 122 * S, CY - 38 * S, CX + 124 * S, CY + 38 * S], fill=255)
    cover = cover.filter(ImageFilter.GaussianBlur(5 * S))
    skin = Image.new("RGBA", (W, H), SKIN + (255,))
    base = Image.composite(skin, base, cover)
    d = ImageDraw.Draw(base)
    hw = w / 2 * S
    top = curve(-hw, hw, -h * 0.30 * S, -h * 0.10 * S)          # upper edge, slight arch
    bot = curve(hw, -hw, -h * 0.30 * S, h * 1.0 * S)            # lower edge, deep smile
    shape = rot(top + bot)
    # lips: pink rim around the opening (bigger copy of the shape, nudged down)
    lip = rot([(x * 1.06, y * 1.18 + 3 * S) for x, y in top + bot])
    d.polygon(lip, fill=(232, 140, 132))
    d.polygon(shape, fill=(98, 22, 34))
    # tongue
    tw = hw * 0.55
    tongue = rot(curve(-tw, tw, h * 0.35 * S, h * 0.42 * S) + curve(tw, -tw, h * 0.35 * S, -h * 0.16 * S))
    if h > 18:
        d.polygon(tongue, fill=(232, 102, 112))
    # teeth band along the top edge
    if teeth:
        th = max(5, h * teeth) * S
        tt = rot(curve(-hw * 0.86, hw * 0.86, -h * 0.30 * S + 2 * S, -h * 0.10 * S) +
                 curve(hw * 0.86, -hw * 0.86, -h * 0.30 * S + th, -h * 0.06 * S))
        d.polygon(tt, fill=(255, 252, 246))
    # outline + corner ticks
    d.line(shape + [shape[0]], fill=(25, 12, 12), width=int(3.2 * S), joint="curve")
    for sx in (-1, 1):
        c = rot([(sx * hw, -h * 0.30 * S)])[0]
        d.ellipse([c[0] - 3 * S, c[1] - 3 * S, c[0] + 3 * S, c[1] + 3 * S], fill=(25, 12, 12))
    out = base.resize((X1 - X0, Y1 - Y0), Image.LANCZOS)
    # fade patch edges to transparent so it blends into the face
    m = Image.new("L", out.size, 0)
    ImageDraw.Draw(m).ellipse([18, 14, out.size[0] - 18, out.size[1] - 14], fill=255)
    out.putalpha(m.filter(ImageFilter.GaussianBlur(10)))
    out.save(f"{OUT}/mouth-{name}.png")

patch(14, w=156, teeth=0.45, name="half")
patch(28, w=164, teeth=0.30, name="open")
patch(42, w=172, teeth=0.26, name="wide")
print("box", X0, Y0, X1, Y1)
