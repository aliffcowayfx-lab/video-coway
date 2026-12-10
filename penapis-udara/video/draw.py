"""Hand-drawn doodle toolkit: ink outlines that 'boil' like hand animation, characters, props.

All shapes are drawn with a thick dark-brown ink outline whose wobble changes ~10 times a
second (set_boil), the look of the sample video: simple cartoon people on a beige stage.
"""
import math
import os

import numpy as np
import skia
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

# ------------------------------------------------------------------ palette (muted, paper-like)
PAPER, BAND, INK = "#F8F6F1", "#E8E0D6", "#3A2D27"
SKIN, BLUSH, WHITE = "#F7D5B8", "#F09C93", "#FFFFFF"
TEAL, CORAL, MUSTARD, NAVY = "#23A9B8", "#E2604F", "#E5A93A", "#35415F"
MINT, PINK, LILAC, BLUE = "#86C9BA", "#E99AA9", "#B49AD8", "#6E9BD1"


def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(c1, c2, f):
    a = hx(c1) if isinstance(c1, str) else c1
    b = hx(c2) if isinstance(c2, str) else c2
    return "#%02X%02X%02X" % tuple(int(round(a[i] + (b[i] - a[i]) * f)) for i in range(3))


def col(h, a=1.0):
    r, g, b = hx(h) if isinstance(h, str) else h
    return skia.ColorSetARGB(int(255 * max(0.0, min(1.0, a))), int(r), int(g), int(b))


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, t0, d):
    return clamp((t - t0) / d) if d > 0 else float(t >= t0)


def eo(x):
    return 1 - (1 - x) ** 3


def eio(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eob(x, s=1.8):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def pop(t, t0, d=0.35):
    return eob(prog(t, t0, d)) if t >= t0 else 0.0


def fade(t, t0, t1, d=0.25):
    """1 inside [t0, t1], easing in/out over d."""
    return eo(prog(t, t0, d)) * (1 - prog(t, t1 - d, d))


# ------------------------------------------------------------------ boil (hand-drawn wobble)
_BOIL = {"fx": None, "seed": 0}


def set_boil(frame):
    seed = frame // 3  # new wobble 10x a second
    if _BOIL["seed"] != seed or _BOIL["fx"] is None:
        _BOIL["seed"] = seed
        _BOIL["fx"] = skia.DiscretePathEffect.Make(11, 1.25, seed * 7919 % 100003)


def boil_seed():
    return _BOIL["seed"]


def ink(w=5.0, colr=INK, a=1.0, wobble=True):
    p = skia.Paint(AntiAlias=True, Color=col(colr, a), Style=skia.Paint.kStroke_Style, StrokeWidth=w,
                   StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)
    if wobble and _BOIL["fx"] is not None:
        p.setPathEffect(_BOIL["fx"])
    return p


def fill(colr, a=1.0, blur=0):
    p = skia.Paint(AntiAlias=True, Color=col(colr, a))
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def shape(c, path, colr=None, w=5.0, a=1.0, line=INK):
    if colr is not None:
        c.drawPath(path, fill(colr, a))
    if w > 0:
        c.drawPath(path, ink(w, line, a))


def circle(cx, cy, r):
    return skia.Path().addCircle(cx, cy, r)


def oval(cx, cy, rx, ry):
    return skia.Path().addOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry))


def rr(x, y, w, h, r):
    return skia.Path().addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r))


def poly(pts, close=True):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    return p


def line(c, x0, y0, x1, y1, w=5.0, colr=INK, a=1.0):
    c.drawPath(skia.Path().moveTo(x0, y0).lineTo(x1, y1), ink(w, colr, a))


def limb(c, pts, w, colr, a=1.0, ow=5.0):
    """A thick outlined stroke (arm / leg) through pts."""
    p = poly(pts, close=False)
    c.drawPath(p, ink(w + 2 * ow, INK, a))
    q = skia.Paint(AntiAlias=True, Color=col(colr, a), Style=skia.Paint.kStroke_Style, StrokeWidth=w,
                   StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)
    c.drawPath(p, q)


def partial(path, f):
    if f >= 1:
        return path
    pm = skia.PathMeasure(path, False)
    d = skia.Path()
    if f > 0:
        pm.getSegment(0, pm.getLength() * f, d, True)
    return d


def heart_path(cx, cy, s):
    p = skia.Path()
    for i in range(81):
        u = i / 80 * 2 * math.pi
        x = 16 * math.sin(u) ** 3
        y = 13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)
        px, py = cx + x * s / 17, cy - y * s / 17 - s * 0.1
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    return p


def heart(c, x, y, s, a=1.0, colr=CORAL):
    if s <= 0.5 or a <= 0:
        return
    shape(c, heart_path(x, y, s), colr, max(3.0, s * 0.12), a)
    c.drawPath(oval(x - s * 0.38, y - s * 0.38, s * 0.12, s * 0.08), fill(WHITE, 0.7 * a))


def star_path(cx, cy, r1, r2, n=5, rot=-90):
    pts = []
    for i in range(2 * n):
        r = r1 if i % 2 == 0 else r2
        u = math.radians(rot + i * 180 / n)
        pts.append((cx + r * math.cos(u), cy + r * math.sin(u)))
    return poly(pts)


def sparkle(c, x, y, r, a=1.0, colr=MUSTARD):
    if r <= 0.5 or a <= 0:
        return
    p = skia.Path()
    p.moveTo(x, y - r)
    p.quadTo(x, y, x + r, y)
    p.quadTo(x, y, x, y + r)
    p.quadTo(x, y, x - r, y)
    p.quadTo(x, y, x, y - r)
    p.close()
    shape(c, p, colr, 3, a)


def check(c, x, y, s, f=1.0, colr=TEAL, w=9):
    p = skia.Path().moveTo(x - 0.5 * s, y).lineTo(x - 0.12 * s, y + 0.38 * s).lineTo(x + 0.55 * s, y - 0.45 * s)
    if f > 0:
        c.drawPath(partial(p, f), ink(w, colr))


def cross(c, x, y, s, f=1.0, colr=CORAL, w=11):
    a = skia.Path().moveTo(x - s, y - s).lineTo(x + s, y + s)
    b = skia.Path().moveTo(x + s, y - s).lineTo(x - s, y + s)
    if f > 0:
        c.drawPath(partial(a, min(1, f * 2)), ink(w, colr))
    if f > 0.5:
        c.drawPath(partial(b, (f - 0.5) * 2), ink(w, colr))


def arrow(c, x0, y0, x1, y1, f=1.0, w=5, colr=INK, bend=0.25):
    """Hand-drawn curved arrow, drawn on with f."""
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    cx, cy = mx - dy * bend, my + dx * bend
    p = skia.Path().moveTo(x0, y0)
    p.quadTo(cx, cy, x1, y1)
    if f <= 0:
        return
    c.drawPath(partial(p, f), ink(w, colr))
    if f >= 0.98:
        ang = math.atan2(y1 - cy, x1 - cx)
        for s in (-1, 1):
            u = ang + math.pi + s * 0.5
            line(c, x1, y1, x1 + 22 * math.cos(u), y1 + 22 * math.sin(u), w, colr)


# ------------------------------------------------------------------ fonts & text
FONTS = {"hand": "PatrickHand.ttf", "title": "Chewy.ttf"}
TF = {k: skia.Typeface.MakeFromFile(os.path.join(HERE, "fonts", v)) for k, v in FONTS.items()}
_fc = {}


def font(name, size):
    key = (name, round(size, 1))
    if key not in _fc:
        f = skia.Font(TF[name], key[1])
        f.setEdging(skia.Font.Edging.kAntiAlias)
        f.setSubpixel(True)
        _fc[key] = f
    return _fc[key]


def tw(s, size, fnt="hand"):
    return font(fnt, size).measureText(s)


def text(c, s, x, y, size, colr=INK, fnt="hand", a=1.0, scale=1.0, rot=0.0, align="c", outline=0,
         outline_col=WHITE):
    """Draw text with its vertical centre at y."""
    if a <= 0.004 or scale <= 0.01:
        return 0
    f = font(fnt, size)
    w = f.measureText(s)
    m = f.getMetrics()
    base = -(m.fAscent + m.fDescent) / 2
    ox = -w / 2 if align == "c" else (0 if align == "l" else -w)
    c.save()
    c.translate(x, y)
    if rot:
        c.rotate(rot)
    if scale != 1:
        c.scale(scale, scale)
    if outline:
        p = skia.Paint(AntiAlias=True, Color=col(outline_col, a), Style=skia.Paint.kStroke_Style,
                       StrokeWidth=outline, StrokeJoin=skia.Paint.kRound_Join)
        c.drawString(s, ox, base, f, p)
    c.drawString(s, ox, base, f, fill(colr, a))
    c.restore()
    return w * scale


# ------------------------------------------------------------------ product images (sticker style)
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


def _sticker(path, height):
    im = Image.open(path).convert("RGBA")
    bbox = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    im = im.crop(bbox)
    w = round(im.width * height / im.height)
    im = im.resize((w, height), Image.LANCZOS)
    pad = 24
    big = Image.new("RGBA", (w + 2 * pad, height + 2 * pad), (0, 0, 0, 0))
    big.paste(im, (pad, pad))
    a = big.getchannel("A").point(lambda v: 255 if v > 60 else 0)
    white = a.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(1))
    inkm = a.filter(ImageFilter.MaxFilter(23)).filter(ImageFilter.GaussianBlur(1))
    out = Image.new("RGBA", big.size, hx(INK) + (0,))
    out.putalpha(inkm)
    wl = Image.new("RGBA", big.size, (255, 255, 255, 0))
    wl.putalpha(white)
    out = Image.alpha_composite(out, wl)
    out = Image.alpha_composite(out, big)
    arr = np.asarray(out).copy()
    return skia.Image.fromarray(arr, colorType=skia.kRGBA_8888_ColorType), pad


PRODUCTS = {
    "studio": _sticker(os.path.join(REPO, "assets", "coway-studio.png"), 640),
    "suite": _sticker(os.path.join(REPO, "assets", "coway-suite.png"), 640),
}


def product(c, which, cx, bottom, h, a=1.0, rot=0.0, sq=1.0, glow=0.0, t=0.0):
    """Product sticker standing on `bottom`, `h` px tall (image part). sq = squash (1 = none)."""
    img, pad = PRODUCTS[which]
    k = h / (img.height() - 2 * pad)
    W_, H_ = img.width() * k, img.height() * k
    c.save()
    c.translate(cx, bottom)
    c.drawPath(oval(0, 0, W_ * 0.42, 14 * k * 2), fill(INK, 0.13 * a))
    if rot:
        c.rotate(rot)
    c.scale(1 / math.sqrt(sq), sq)
    if glow > 0:
        # soft teal glow from the top ring
        r = W_ * 0.6
        p = skia.Paint(AntiAlias=True)
        top = -H_ + pad * k + h * 0.05
        p.setShader(skia.GradientShader.MakeRadial(skia.Point(0, top), r,
                                                   [col(TEAL, 0.35 * glow * a), col(TEAL, 0)], [0, 1]))
        c.drawCircle(0, top, r, p)
    paint = skia.Paint(AntiAlias=True)
    paint.setAlphaf(a)
    c.drawImageRect(img, skia.Rect.MakeXYWH(-W_ / 2, -H_ + pad * k, W_, H_), SAMP, paint)
    c.restore()
    return W_, H_


def product_top(which, bottom, h):
    """y of the top of the product (image part)."""
    return bottom - h


def clean_air(c, cx, top, w, t, a=1.0, spread=1.0, n=3, colr=TEAL):
    """Wavy teal 'clean air' strokes rising from a purifier's top."""
    if a <= 0:
        return
    for i in range(n):
        ph = (t * 0.55 + i / n) % 1.0
        x0 = cx + (i - (n - 1) / 2) * w * 0.28
        p = skia.Path()
        for j in range(26):
            u = j / 25
            y = top - 10 - u * 160 * spread
            x = x0 + math.sin(u * 7 + t * 3 + i) * 18 * (0.4 + u) + (x0 - cx) * u * 1.4 * spread
            p.moveTo(x, y) if j == 0 else p.lineTo(x, y)
        seg = skia.Path()
        pm = skia.PathMeasure(p, False)
        L = pm.getLength()
        s0, s1 = max(0, (ph - 0.35) * L * 1.5), min(L, ph * L * 1.5)
        if s1 > s0:
            pm.getSegment(s0, s1, seg, True)
            fa = a * (1 - ph) ** 0.6
            q = ink(7, colr, fa)
            c.drawPath(seg, q)


# ------------------------------------------------------------------ characters
LOOK = {
    "aina": dict(top=MINT, dress=True, tudung=PINK, hair=None),
    "liana": dict(top="#F2C46D", dress=True, tudung=LILAC, hair=None),
    "ayah": dict(top="#D9C3A0", dress=False, pants="#8C6A55", sarung="#8C6A55", kopiah=True, old=True,
                 hair="#E9E6E0"),
    "amir": dict(top=BLUE, dress=False, pants="#55586A", hair="#3A2D27", beard=True),
    "kid1": dict(top=CORAL, dress=False, pants="#55586A", hair="#3A2D27", kid=True),
    "kid2": dict(top="#8BC07A", dress=True, tudung=None, hair="#3A2D27", kid=True, pigtails=True),
}


def blink(t, off):
    u = (t + off) % 3.7
    return u < 0.13


def face(c, t, who, eyes="open", mouth="smile", blush=False, look=0.0, brow=None, tears=0.0, red_eyes=0.0):
    """Face features around (0,0) = head centre, head radius ~ 72."""
    L = LOOK[who]
    ex, ey = 26, 2
    if eyes == "open" and blink(t, hash(who) % 7 * 0.43):
        eyes = "closed"
    for s in (-1, 1):
        x = s * ex + look * 6
        if red_eyes > 0:
            c.drawPath(oval(x, ey, 17, 12), fill(CORAL, 0.55 * red_eyes))
        if eyes == "open":
            c.drawCircle(x, ey, 7.5, fill(INK))
            c.drawCircle(x + 2.2, ey - 2.4, 2.2, fill(WHITE))
        elif eyes == "wide":
            shape(c, circle(x, ey, 12), WHITE, 3.5)
            c.drawCircle(x + look * 3, ey + 1, 5.5, fill(INK))
        elif eyes == "closed":
            c.drawPath(skia.Path().moveTo(x - 10, ey + 1).quadTo(x, ey + 8, x + 10, ey + 1), ink(4.5))
        elif eyes == "happy":
            c.drawPath(skia.Path().moveTo(x - 10, ey + 4).quadTo(x, ey - 9, x + 10, ey + 4), ink(4.5))
        elif eyes == "tired":
            c.drawCircle(x, ey + 1, 6.5, fill(INK))
            c.drawPath(skia.Path().moveTo(x - 11, ey - 5).lineTo(x + 11, ey - 5), ink(3.5))
            c.drawPath(skia.Path().moveTo(x - 9, ey + 12).quadTo(x, ey + 16, x + 9, ey + 12), ink(2.5, a=0.6))
        elif eyes == "wink":
            if s < 0:
                c.drawPath(skia.Path().moveTo(x - 10, ey + 4).quadTo(x, ey - 9, x + 10, ey + 4), ink(4.5))
            else:
                c.drawCircle(x, ey, 7.5, fill(INK))
        if brow == "worried":
            line(c, x - 11 * s * -1, ey - 20 + 0, x + 9 * s * -1, ey - 14, 4)
            c.drawPath(skia.Path().moveTo(x - s * 12, ey - 14).lineTo(x + s * 10, ey - 22), ink(4))
        elif brow == "up":
            c.drawPath(skia.Path().moveTo(x - 10, ey - 22).quadTo(x, ey - 29, x + 10, ey - 22), ink(4))
        elif brow == "think":
            c.drawPath(skia.Path().moveTo(x - 10, ey - 19 - (s > 0) * 6).lineTo(x + 10, ey - 21), ink(4))
    if tears > 0:
        for s in (-1, 1):
            y = ey + 12 + (t * 60 % 30)
            p = skia.Path().moveTo(s * ex, y - 10).quadTo(s * ex + 7, y + 4, s * ex, y + 8).quadTo(s * ex - 7, y + 4,
                                                                                                  s * ex, y - 10)
            shape(c, p, "#9FD8F0", 2.5, tears)
    if blush:
        for s in (-1, 1):
            c.drawPath(oval(s * 44, 22, 12, 7), fill(BLUSH, 0.55))
    my = 30
    if L.get("old"):
        # moustache
        p = skia.Path().moveTo(-24, my - 4).quadTo(-12, my - 14, 0, my - 7).quadTo(12, my - 14, 24, my - 4)
        p.quadTo(12, my - 2, 0, my - 4).quadTo(-12, my - 2, -24, my - 4).close()
        shape(c, p, "#F2F0EC", 3)
        my += 8
    if L.get("beard"):
        p = skia.Path().moveTo(-56, 14).quadTo(-46, 66, 0, 70).quadTo(46, 66, 56, 14)
        p.quadTo(40, 50, 0, 54).quadTo(-40, 50, -56, 14).close()
        shape(c, p, "#5A463C", 3.5)
    if mouth == "smile":
        c.drawPath(skia.Path().moveTo(-14, my).quadTo(0, my + 13, 14, my), ink(4.5))
    elif mouth == "grin":
        p = skia.Path().moveTo(-18, my - 2).lineTo(18, my - 2).quadTo(17, my + 20, 0, my + 20).quadTo(-17, my + 20, -18,
                                                                                                      my - 2).close()
        shape(c, p, "#8E3B3B", 4)
        c.drawPath(oval(0, my + 13, 8, 4.5), fill(CORAL))
    elif mouth == "open":
        shape(c, oval(0, my + 6, 11, 13), "#8E3B3B", 4)
    elif mouth == "o":
        shape(c, oval(0, my + 4, 6, 7), "#8E3B3B", 3.5)
    elif mouth == "flat":
        c.drawPath(skia.Path().moveTo(-11, my + 4).lineTo(11, my + 4), ink(4.5))
    elif mouth == "frown":
        c.drawPath(skia.Path().moveTo(-13, my + 9).quadTo(0, my - 3, 13, my + 9), ink(4.5))
    elif mouth == "wavy":
        c.drawPath(skia.Path().moveTo(-15, my + 5).quadTo(-8, my - 2, 0, my + 5).quadTo(8, my + 12, 15, my + 5),
                   ink(4))
    elif mouth == "shh":
        c.drawPath(oval(0, my + 4, 6, 4), fill("#8E3B3B"))


def head(c, t, who, x, y, s=1.0, rot=0.0, **fx):
    """Head centred at (x, y). fx: eyes, mouth, blush, look, brow, tears, red_eyes, red_nose."""
    L = LOOK[who]
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    if rot:
        c.rotate(rot)
    r = 72
    if L.get("tudung"):
        tud = L["tudung"]
        drape = skia.Path().moveTo(-r - 12, -4).cubicTo(-r - 18, 60, -80, 92, -62, 112)
        drape.quadTo(0, 126, 62, 112).cubicTo(80, 92, r + 18, 60, r + 12, -4).close()
        shape(c, drape, tud, 5)
        shape(c, circle(0, -4, r + 14), tud, 5)
        shape(c, oval(0, 8, r - 10, r - 8), SKIN, 4)
        c.drawPath(skia.Path().moveTo(-r + 6, -30).quadTo(0, -62, r - 6, -30), ink(3, a=0.35))
        c.translate(0, 10)
    else:
        if L.get("pigtails"):
            for s_ in (-1, 1):
                shape(c, circle(s_ * (r + 6), -8, 22), L["hair"], 4)
        shape(c, circle(0, 0, r), SKIN, 5)
        # ears
        for s_ in (-1, 1):
            shape(c, oval(s_ * (r - 2), 8, 11, 15), SKIN, 4)
        if L.get("old"):
            for s_ in (-1, 1):
                shape(c, oval(s_ * (r - 14), -6, 16, 24), L["hair"], 3.5)
        elif L.get("hair"):
            p = skia.Path().moveTo(-r - 2, 6).quadTo(-r - 6, -r - 10, 6, -r - 6).quadTo(r + 8, -r + 6, r + 2, 4)
            p.quadTo(r - 6, -26, r - 26, -40).quadTo(-6, -24, -30, -44).quadTo(-r + 14, -20, -r - 2, 6).close()
            shape(c, p, L["hair"], 4.5)
        if L.get("kopiah"):
            shape(c, rr(-50, -r - 18, 100, 42, 12), WHITE, 4.5)
            for i in range(4):
                c.drawPath(skia.Path().moveTo(-40 + i * 27, -r - 6).lineTo(-30 + i * 27, -r - 6), ink(2.5, a=0.5))
    fxe = {k: v for k, v in fx.items() if k not in ("red_nose", "glasses")}
    face(c, t, who, **fxe)
    if L.get("old"):
        for s_ in (-1, 1):
            c.drawPath(circle(s_ * 26, 2, 17), ink(3.5))
        line(c, -9, 0, 9, 0, 3.5)
    if fx.get("red_nose"):
        c.drawPath(oval(0, 18, 9, 7), fill(CORAL, 0.85))
    c.restore()


def arm_pts(side, a1, a2, sx=42, sy=-190, L1=56, L2=54):
    """side -1 = left of screen. angles in degrees from straight down, positive = outward."""
    x0, y0 = side * sx, sy
    u1, u2 = math.radians(a1), math.radians(a2)
    x1, y1 = x0 + side * math.sin(u1) * L1, y0 + math.cos(u1) * L1
    x2, y2 = x1 + side * math.sin(u2) * L2, y1 + math.cos(u2) * L2
    return [(x0, y0), (x1, y1), (x2, y2)]


def person(c, t, who, x, foot, s=1.0, arms=((12, 12), (12, 12)), bob=0.0, hrot=0.0, walk=None, a=1.0,
           hold=None, flip=False, **fx):
    """Full body. arms = ((left upper, left fore), (right upper, right fore)) in degrees.
    hold: 'phone_r' puts a phone in the right hand, 'phone_ear' a phone held to the right ear."""
    L = LOOK[who]
    if a < 1:
        c.saveLayerAlpha(None, int(255 * a))
    c.save()
    c.translate(x, foot)
    c.drawPath(oval(0, 0, 70 * s, 11 * s), fill(INK, 0.12))
    sc = s * (0.72 if L.get("kid") else 1.0)
    c.scale(sc * (-1 if flip else 1), sc)
    y_b = -abs(math.sin(walk * math.pi)) * 10 if walk is not None else 0
    c.translate(0, y_b + bob)
    # legs
    sw = math.sin(walk * math.pi) * 14 if walk is not None else 0
    ws = math.sin(walk * 2 * math.pi) if walk is not None else 0.0
    for sd in (-1, 1):
        lx = sd * 20
        ly = -14 - max(0.0, sd * ws) * 16
        legc = L.get("pants", SKIN)
        limb(c, [(sd * 20, -80), (lx, ly)], 24, SKIN if L.get("dress") else legc)
        shape(c, oval(lx + sd * 6, ly + 6, 20, 10), INK, 0)
    # body
    top = L["top"]
    if L.get("dress"):
        p = poly([(-44, -205), (44, -205), (70, -22), (-70, -22)])
        shape(c, p, top, 5)
        c.drawPath(skia.Path().moveTo(-62, -60).lineTo(62, -60), ink(3, a=0.3))
    else:
        p = poly([(-44, -205), (44, -205), (54, -70), (-54, -70)])
        if L.get("sarung"):
            p = poly([(-44, -205), (44, -205), (58, -60), (-58, -60)])
            shape(c, p, top, 5)
            shape(c, poly([(-52, -120), (52, -120), (58, -60), (-58, -60)]), L["sarung"], 4.5)
            for i in range(-2, 3):
                c.drawPath(skia.Path().moveTo(i * 20, -118).lineTo(i * 22, -62), ink(2.5, "#5E4434", 0.7))
        else:
            shape(c, p, top, 5)
            if who == "amir":
                c.drawPath(poly([(-14, -205), (0, -180), (14, -205)], close=False), ink(3.5))
                for i in range(3):
                    c.drawCircle(0, -165 + i * 30, 3.5, fill(INK))
    # arms
    (l1, l2), (r1, r2) = arms
    if walk is not None:
        l1, r1 = l1 - sw * 1.2, r1 + sw * 1.2
    sleeve = top
    for side, (u1, u2) in ((-1, (l1, l2)), (1, (r1, r2))):
        pts = arm_pts(side, u1, u2)
        limb(c, pts, 22, sleeve)
        shape(c, circle(pts[2][0], pts[2][1], 13), SKIN, 4)
        if side == 1 and hold in ("phone_r", "phone_ear"):
            hx_, hy_ = pts[2]
            c.save()
            c.translate(hx_, hy_ - 14)
            c.rotate(-12 if hold == "phone_r" else 18)
            shape(c, rr(-17, -30, 34, 58, 7), "#2F3A4A", 4)
            c.drawPath(rr(-12, -24, 24, 42, 4), fill("#9FE3EA" if hold == "phone_r" else "#5D6C80"))
            c.restore()
            shape(c, circle(hx_, hy_, 13), SKIN, 4)
    c.restore()
    head(c, t, who, x, foot + (y_b + bob - 272) * sc, sc, rot=hrot, **fx)
    if a < 1:
        c.restore()


def head_y(who, foot, s=1.0):
    sc = s * (0.72 if LOOK[who].get("kid") else 1.0)
    return foot - 272 * sc


# ------------------------------------------------------------------ props
def cat(c, t, x, foot, s=1.0, pose="sit", flip=False, hop=0.0, a=1.0):
    c.save()
    c.translate(x, foot)
    c.drawPath(oval(0, 0, 52 * s, 8 * s), fill(INK, 0.12 * a))
    c.scale(s * (-1 if flip else 1), s)
    c.translate(0, -hop)
    orange, stripe = "#F0A35E", "#C9773A"
    # tail
    sway = math.sin(t * 3.2) * 18
    p = skia.Path().moveTo(38, -20).cubicTo(80, -20, 70 + sway, -70, 90 + sway, -95)
    c.drawPath(p, ink(22, INK, a))
    c.drawPath(p, skia.Paint(AntiAlias=True, Color=col(orange, a), Style=skia.Paint.kStroke_Style, StrokeWidth=13,
                             StrokeCap=skia.Paint.kRound_Cap))
    if pose == "sit":
        shape(c, oval(10, -42, 46, 42), orange, 5, a)
    else:
        shape(c, oval(10, -36, 62, 30), orange, 5, a)
    for i in range(3):
        c.drawPath(skia.Path().moveTo(-6 + i * 18, -78 + (pose != "sit") * 14).quadTo(0 + i * 18, -60, -6 + i * 18,
                                                                                       -48), ink(4, stripe, a))
    hx_, hy_ = (-30, -84) if pose == "sit" else (-50, -66)
    for sd in (-1, 1):
        shape(c, poly([(hx_ + sd * 14, hy_ - 26), (hx_ + sd * 34, hy_ - 52), (hx_ + sd * 36, hy_ - 14)]), orange, 4.5,
              a)
    shape(c, circle(hx_, hy_, 34), orange, 5, a)
    for sd in (-1, 1):
        c.drawPath(skia.Path().moveTo(hx_ + sd * 15 - 5, hy_ - 2).quadTo(hx_ + sd * 15, hy_ + 3, hx_ + sd * 15 + 5,
                                                                         hy_ - 2), ink(3.5, a=a))
        line(c, hx_ + sd * 22, hy_ + 10, hx_ + sd * 50, hy_ + 6, 2.5, a=a)
        line(c, hx_ + sd * 22, hy_ + 15, hx_ + sd * 48, hy_ + 18, 2.5, a=a)
    c.drawPath(poly([(hx_ - 5, hy_ + 7), (hx_ + 5, hy_ + 7), (hx_, hy_ + 12)]), fill("#D9687A", a))
    c.restore()


def phone(c, x, y, s=1.0, rot=0.0, screen="#9FE3EA", a=1.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    shape(c, rr(-80, -150, 160, 300, 26), "#2F3A4A", 6, a)
    c.drawPath(rr(-66, -126, 132, 240, 12), fill(screen, a))
    c.drawPath(rr(-22, -141, 44, 8, 4), fill("#1E2632", a))
    c.restore()


def bubble(c, x, y, w, h, tail=(0, 1), s=1.0, colr=WHITE, a=1.0, think=False):
    """Speech bubble centred at (x, y); tail = direction (dx, dy) toward the speaker."""
    if s <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    if think:
        shape(c, rr(-w / 2, -h / 2, w, h, h / 2.2), colr, 5, a)
        for i, r in enumerate((16, 11)):
            shape(c, circle(tail[0] * (w / 2 * 0.4 + i * 34), h / 2 + 22 + i * 30, r), colr, 4, a)
    else:
        p = skia.Path()
        p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), 34, 34))
        tx = tail[0] * w * 0.25
        tp = poly([(tx - 22, h / 2 - 8), (tx + 22, h / 2 - 8), (tx + tail[0] * 46, h / 2 + 48)])
        p2 = skia.Op(p, tp, skia.PathOp.kUnion_PathOp)
        shape(c, p2, colr, 5, a)
    c.restore()


def house(c, x, foot, s=1.0, a=1.0, night=0.0):
    """Malay kampung house on stilts."""
    c.save()
    c.translate(x, foot)
    c.scale(s, s)
    for sx in (-110, -40, 40, 110):
        shape(c, rr(sx - 7, -70, 14, 70, 3), "#8C6A55", 4, a)
    shape(c, rr(-140, -230, 280, 165, 6), "#C99B6D", 5, a)
    for i in range(1, 7):
        c.drawPath(skia.Path().moveTo(-140, -230 + i * 23).lineTo(140, -230 + i * 23), ink(2.5, a=0.35 * a))
    shape(c, poly([(-180, -222), (0, -350), (180, -222)]), "#A0533F", 5, a)
    win = mix("#FFE7A3", "#FFD25A", night)
    shape(c, rr(-90, -195, 70, 70, 4), win, 4.5, a)
    line(c, -55, -195, -55, -125, 3, a=a)
    shape(c, rr(30, -200, 70, 135, 4), "#8C6A55", 4.5, a)
    shape(c, poly([(-60, -65), (60, -65), (80, 0), (-80, 0)]), None, 0)
    for i in range(4):  # stairs
        line(c, 40 + i * 12, -60 + i * 18, 100 + i * 12, -60 + i * 18, 4, a=a)
    c.restore()


def city(c, x, foot, s=1.0, a=1.0):
    c.save()
    c.translate(x, foot)
    c.scale(s, s)
    for bx, bw, bh, colr in ((-150, 90, 330, "#A9B7C6"), (-55, 110, 430, "#8FA3B8"), (60, 85, 290, "#B9C4CF"),
                             (150, 70, 220, "#9DAFC2")):
        shape(c, rr(bx - bw / 2, -bh, bw, bh, 4), colr, 5, a)
        for r_ in range(int(bh // 50) - 1):
            for k in range(2):
                c.drawPath(rr(bx - bw / 2 + 14 + k * (bw / 2 - 4), -bh + 22 + r_ * 50, bw / 2 - 26, 24, 3),
                           fill("#F7F3E8", 0.9 * a))
    c.restore()


def bed(c, x, foot, w=520, a=1.0):
    shape(c, rr(x - w / 2, foot - 120, w, 95, 14), "#B88A62", 5, a)
    shape(c, rr(x - w / 2 - 20, foot - 230, 34, 230, 10), "#9C7150", 5, a)
    shape(c, rr(x + w / 2 - 14, foot - 165, 30, 165, 10), "#9C7150", 5, a)
    shape(c, rr(x - w / 2 + 6, foot - 150, w - 10, 40, 14), WHITE, 4.5, a)


def blanket(c, x, foot, w=380, a=1.0, breathe=0.0, colr="#7FA7D9"):
    p = skia.Path()
    top = foot - 175 - breathe * 6
    p.moveTo(x - w / 2, foot - 108)
    p.quadTo(x - w / 2 - 10, top + 10, x - w / 2 + 40, top)
    p.quadTo(x, top - 26, x + w / 2 - 20, top + 14)
    p.quadTo(x + w / 2 + 10, foot - 140, x + w / 2, foot - 108)
    p.close()
    shape(c, p, colr, 5, a)
    for i in range(3):
        c.drawPath(skia.Path().moveTo(x - w / 2 + 70 + i * 100, top + 8).quadTo(x - w / 2 + 90 + i * 100, foot - 140,
                                                                               x - w / 2 + 70 + i * 100, foot - 112),
                   ink(3, a=0.3 * a))


def pillow(c, x, y, a=1.0):
    shape(c, rr(x - 75, y - 32, 150, 64, 30), WHITE, 4.5, a)


def sofa(c, x, foot, w=520, colr="#E5A93A", a=1.0):
    shape(c, rr(x - w / 2, foot - 260, w, 150, 40), mix(colr, "#FFFFFF", 0.1), 5, a)
    shape(c, rr(x - w / 2 + 10, foot - 140, w - 20, 80, 20), colr, 5, a)
    for sd in (-1, 1):
        shape(c, rr(x + sd * (w / 2 - 30) - 40, foot - 190, 80, 150, 34), mix(colr, "#000000", 0.08), 5, a)
    for sd in (-1, 1):
        shape(c, rr(x + sd * (w / 2 - 70) - 9, foot - 60, 18, 60, 4), "#8C6A55", 4, a)


def window(c, x, y, w=200, h=170, night=0.0, a=1.0):
    sky = mix("#BFE6F2", NAVY, night)
    shape(c, rr(x - w / 2, y - h / 2, w, h, 10), sky, 5, a)
    line(c, x, y - h / 2, x, y + h / 2, 4, a=a)
    line(c, x - w / 2, y, x + w / 2, y, 4, a=a)
    if night > 0.5:
        shape(c, skia.Path().addCircle(x + w / 4, y - h / 4, 20), "#FFF2B0", 3, a * (night - 0.5) * 2)


def moon(c, x, y, r=52, a=1.0):
    p = skia.Path()
    p.addCircle(x, y, r)
    q = skia.Path().addCircle(x + r * 0.45, y - r * 0.25, r * 0.85)
    out = skia.Op(p, q, skia.PathOp.kDifference_PathOp)
    shape(c, out, "#FFE9A6", 5, a)


def dust(c, t, rect, n, seed, a=1.0, suck=0.0, target=(0, 0)):
    """Floating fuzzy dust / fur specks inside rect (x, y, w, h). suck 0..1 pulls them into target."""
    if a <= 0:
        return
    rng = np.random.default_rng(seed)
    x0, y0, w, h = rect
    for i in range(n):
        px, py = rng.uniform(x0, x0 + w), rng.uniform(y0, y0 + h)
        ph, sp, r = rng.uniform(0, 6.28), rng.uniform(0.4, 1.0), rng.uniform(5, 11)
        px += math.sin(t * sp + ph) * 22
        py += math.cos(t * sp * 0.8 + ph) * 16
        k = clamp(suck * 1.6 - i / n * 0.6)
        k = eio(k)
        px, py = px + (target[0] - px) * k, py + (target[1] - py) * k
        aa = a * (1 - k)
        if aa <= 0.02:
            continue
        shape(c, circle(px, py, r * (1 - 0.5 * k)), "#B5A596", 2.5, aa)


def frame_card(c, x, y, w, h, a=1.0, s=1.0):
    """Ornate framed card (like the sample's closing text card)."""
    if a <= 0 or s <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    shape(c, rr(-w / 2 - 18, -h / 2 - 18, w + 36, h + 36, 30), "#EDE6DC", 5, a)
    shape(c, rr(-w / 2, -h / 2, w, h, 18), WHITE, 4, a)
    c.drawPath(rr(-w / 2 + 12, -h / 2 + 12, w - 24, h - 24, 12), ink(3, a=0.8 * a))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (w / 2 + 2), sy * (h / 2 + 2)
            shape(c, circle(cx, cy, 20), WHITE, 4, a)
            c.drawPath(skia.Path().moveTo(cx - sx * 4, cy).quadTo(cx - sx * 30, cy - sy * 30, cx - sx * 60, cy - sy * 4),
                       ink(3.5, a=a))
            c.drawPath(skia.Path().moveTo(cx, cy - sy * 4).quadTo(cx - sx * 30, cy - sy * 30, cx - sx * 4, cy - sy * 60),
                       ink(3.5, a=a))
    for sx in (-1, 1):  # side curls
        cx = sx * (w / 2 + 9)
        c.drawPath(skia.Path().moveTo(cx, -30).quadTo(cx + sx * 26, 0, cx, 30), ink(4, a=a))
        shape(c, circle(cx + sx * 4, 0, 8), WHITE, 3.5, a)
    c.restore()


def van(c, x, foot, s=1.0, t=0.0, a=1.0):
    c.save()
    c.translate(x, foot)
    c.scale(s, s)
    bob = math.sin(t * 22) * 2
    c.translate(0, bob)
    shape(c, rr(-200, -190, 290, 150, 18), WHITE, 5, a)
    shape(c, poly([(90, -150), (150, -150), (195, -95), (195, -40), (90, -40)]), "#F1EFEA", 5, a)
    shape(c, poly([(102, -140), (145, -140), (180, -98), (102, -98)]), "#BFE6F2", 4, a)
    c.drawPath(rr(-200, -100, 395, 18, 0), fill(TEAL, a))
    text(c, "coway", -55, -142, 58, INK, "title", a)
    c.restore()
    for wx in (-130, 120):
        c.save()
        c.translate(x + wx * s, foot - 30 * s)
        c.rotate(t * 720)
        shape(c, circle(0, 0, 32 * s), "#3A3F4A", 5, a)
        shape(c, circle(0, 0, 12 * s), "#C9CED6", 3, a)
        line(c, 0, -12 * s, 0, 12 * s, 3, a=a)
        c.restore()


def pin(c, x, y, s=1.0, colr=CORAL, a=1.0):
    if s <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    p = skia.Path().moveTo(0, 0).cubicTo(-14, -22, -30, -36, -30, -56).cubicTo(-30, -74, -16, -86, 0, -86)
    p.cubicTo(16, -86, 30, -74, 30, -56).cubicTo(30, -36, 14, -22, 0, 0).close()
    shape(c, p, colr, 4.5, a)
    shape(c, circle(0, -57, 11), WHITE, 3.5, a)
    c.restore()


def vortex(c, cx, cy, r, t, a=1.0, colr=TEAL):
    """Rotating spiral strokes (Hyper Vortex)."""
    if a <= 0:
        return
    for k in range(3):
        p = skia.Path()
        for i in range(90):
            u = i / 89
            ang = u * 4.2 + k * 2.094 - t * 2.6
            rr_ = r * (0.12 + 0.88 * u)
            px, py = cx + math.cos(ang) * rr_, cy + math.sin(ang) * rr_ * 0.55
            p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
        c.drawPath(p, ink(9 - k * 2, colr, a * (0.9 - k * 0.2)))


def calendar(c, x, y, label, flip=0.0, a=1.0):
    shape(c, rr(x - 95, y - 105, 190, 210, 16), WHITE, 5, a)
    c.drawPath(rr(x - 95, y - 105, 190, 58, 16), fill(CORAL, a))
    c.drawPath(rr(x - 95, y - 105, 190, 210, 16), ink(5, a=a))
    for sx in (-1, 1):
        shape(c, rr(x + sx * 45 - 8, y - 125, 16, 40, 8), "#C9CED6", 4, a)
    text(c, label, x, y + 25, 86, INK, "title", a)
    if flip > 0:
        c.save()
        k = 1 - flip
        c.translate(x, y - 47)
        c.scale(1, max(0.0, k))
        shape(c, rr(-95, 0, 190, 152, 10), "#F3EEE6", 4, a)
        c.restore()
