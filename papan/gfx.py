"""Drawing helpers shared by the renderer and the thumbnail: paints, fonts, text, paths, the hand."""
import math
import os

import skia

HERE = os.path.dirname(os.path.abspath(__file__))


def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def col(h, a=1.0):
    r, g, b = hx(h) if isinstance(h, str) else h
    return skia.ColorSetARGB(int(255 * max(0, min(1, a))), int(r), int(g), int(b))


def mix(c1, c2, f):
    a = hx(c1) if isinstance(c1, str) else c1
    b = hx(c2) if isinstance(c2, str) else c2
    return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


# ink colours (marker pens)
NAVY, RED, GREEN, INK, ORANGE, PURPLE = "#1D2B6B", "#E0313C", "#11895A", "#22252B", "#F07A12", "#6B3FC4"
TEAL, WHITE, SKIN = "#0A8F9C", "#FFFFFF", "#F2B98F"
HILITE = {"y": "#FFE45C", "p": "#FF9EC7", "g": "#8EF0B4", "b": "#9FD8FF", "o": "#FFC27A"}


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, t0, d):
    return clamp((t - t0) / d) if d > 0 else float(t >= t0)


def eo(x):
    return 1 - (1 - x) ** 3


def eio(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eob(x, s=1.9):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def pop(t, t0, d=0.38):
    return eob(prog(t, t0, d)) if t >= t0 else 0.0


# ------------------------------------------------------------------ fonts
FONT_FILES = {
    "hand": "Kalam-Bold.ttf",
    "handr": "Kalam-Regular.ttf",
    "brush": "CaveatBrush-Regular.ttf",
    "black": "Poppins-Black.ttf",
    "xb": "Poppins-ExtraBold.ttf",
    "bold": "Poppins-Bold.ttf",
}
TF = {k: skia.Typeface.MakeFromFile(os.path.join(HERE, "fonts", v)) for k, v in FONT_FILES.items()}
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


def P(colr, a=1.0, stroke=0, cap=True, blur=0):
    p = skia.Paint(AntiAlias=True, Color=col(colr, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap:
            p.setStrokeCap(skia.Paint.kRound_Cap)
            p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def text(c, s, x, y, size, colr=INK, fnt="hand", alpha=1.0, align="c", stroke=0, stroke_col=WHITE,
         shadow=0.0, scale=1.0, rot=0.0):
    """Draw s with its vertical centre on y. Returns its width."""
    if alpha <= 0.004 or not s:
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
    if shadow:
        c.drawString(s, ox, base + size * 0.06, f, P("#000000", 0.35 * shadow * alpha, blur=size * 0.08))
    if stroke:
        c.drawString(s, ox, base, f, P(stroke_col, alpha, stroke=stroke))
    c.drawString(s, ox, base, f, P(colr, alpha))
    c.restore()
    return w


def rrect(c, x, y, w, h, r, paint):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r), paint)


def partial(path, f):
    if f >= 1:
        return path
    pm = skia.PathMeasure(path, False)
    d = skia.Path()
    if f <= 0:
        return d
    # a path can hold several contours: walk them in order
    total = 0.0
    lens = []
    while True:
        lens.append(pm.getLength())
        total += lens[-1]
        if not pm.nextContour():
            break
    want = total * f
    pm = skia.PathMeasure(path, False)
    for L in lens:
        if want <= 0:
            break
        pm.getSegment(0, min(L, want), d, True)
        want -= L
        pm.nextContour()
    return d


def path_point(path, f):
    """Point at fraction f along all contours of path (for the pen tip)."""
    pm = skia.PathMeasure(path, False)
    lens = []
    while True:
        lens.append(pm.getLength())
        if not pm.nextContour():
            break
    total = sum(lens) or 1
    want = total * clamp(f)
    pm = skia.PathMeasure(path, False)
    for L in lens:
        if want <= L + 1e-6:
            pt, _ = pm.getPosTan(max(0.0, want))
            return pt.x(), pt.y()
        want -= L
        pm.nextContour()
    pt, _ = pm.getPosTan(lens[-1])
    return pt.x(), pt.y()


def wobble(path, amp=1.6, seed=0):
    """Make a clean path look hand drawn: resample and jitter it a little."""
    import random
    rnd = random.Random(seed)
    out = skia.Path()
    pm = skia.PathMeasure(path, False)
    while True:
        L = pm.getLength()
        n = max(2, int(L / 9))
        ph = rnd.uniform(0, 6.28)
        fr = rnd.uniform(0.02, 0.05)
        for i in range(n + 1):
            pt, tg = pm.getPosTan(L * i / n)
            d = amp * math.sin(ph + i * 9 * fr * 6.28 / 6) * (0.6 + 0.4 * math.sin(i * 0.7 + ph))
            x, y = pt.x() - tg.y() * d, pt.y() + tg.x() * d
            if i == 0:
                out.moveTo(x, y)
            else:
                out.lineTo(x, y)
        if not pm.nextContour():
            break
    return out


# ------------------------------------------------------------------ the hand holding a marker
def _hand_paths():
    """All in a local frame: marker tip at (0,0), pen axis along +x (towards the wrist)."""
    tip = skia.Path().moveTo(-2, 0).lineTo(30, -11).lineTo(30, 11).close()
    body = skia.Path()
    body.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(28, -17, 300, 17), 9, 9))
    collar = skia.Path()
    collar.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(26, -15, 58, 15), 5, 5))
    # palm: a soft blob gripping the pen from behind
    palm = skia.Path()
    palm.moveTo(120, -46)
    palm.cubicTo(175, -92, 300, -96, 360, -40)
    palm.cubicTo(400, -2, 395, 70, 350, 110)
    palm.cubicTo(300, 150, 200, 140, 160, 96)
    palm.cubicTo(130, 66, 112, 40, 118, 14)
    palm.close()
    # index finger lying along the top of the marker
    index = skia.Path()
    index.moveTo(250, -64)
    index.cubicTo(200, -60, 120, -48, 84, -30)
    index.cubicTo(66, -20, 70, 4, 92, 4)
    index.cubicTo(140, 2, 210, -6, 262, -14)
    index.close()
    # thumb under the marker
    thumb = skia.Path()
    thumb.moveTo(250, 70)
    thumb.cubicTo(200, 60, 140, 44, 112, 30)
    thumb.cubicTo(92, 20, 98, 2, 120, 4)
    thumb.cubicTo(170, 8, 230, 18, 270, 28)
    thumb.close()
    nail = skia.Path()
    nail.addOval(skia.Rect.MakeLTRB(80, -27, 112, -5))
    # folded fingers (knuckles) under the palm
    kn = skia.Path()
    kn.moveTo(200, 104)
    kn.cubicTo(230, 140, 300, 146, 330, 118)
    arm = skia.Path()
    arm.moveTo(320, -80)
    arm.lineTo(1500, -150)
    arm.lineTo(1500, 190)
    arm.lineTo(330, 120)
    arm.close()
    sleeve = skia.Path()
    sleeve.moveTo(560, -112)
    sleeve.cubicTo(548, -40, 552, 80, 576, 170)
    sleeve.lineTo(1600, 260)
    sleeve.lineTo(1600, -220)
    sleeve.close()
    cuff = skia.Path()
    cuff.moveTo(560, -112)
    cuff.cubicTo(548, -40, 552, 80, 576, 170)
    return dict(tip=tip, body=body, collar=collar, palm=palm, index=index, thumb=thumb, nail=nail,
                kn=kn, arm=arm, sleeve=sleeve, cuff=cuff)


HAND = _hand_paths()
HAND_ANGLE = 34  # degrees below the horizontal, pen pointing up-left


def draw_hand(c, x, y, ink=INK, scale=1.0, lift=0.0, angle=HAND_ANGLE, sleeve="#1E88E5"):
    """Marker tip at (x, y). lift: 0 = touching the board, 1 = raised (bigger, shadow further)."""
    hp = HAND
    sc = scale * (1 + 0.05 * lift)
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(sc, sc)
    # drop shadow on the board
    c.save()
    c.translate(26 + 40 * lift, 34 + 50 * lift)
    sh = P("#1B1030", 0.18 - 0.05 * lift, blur=16 + 10 * lift)
    for k in ("arm", "palm", "body", "index", "thumb"):
        c.drawPath(hp[k], sh)
    c.restore()
    skin = SKIN
    skin_d = "#D9946A"
    skin_l = "#F9CFAE"
    # arm with a soft tonal gradient across it
    pa = skia.Paint(AntiAlias=True)
    pa.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(0, -150), skia.Point(0, 190)], [col(skin_l), col(skin), col(skin_d)], [0, 0.45, 1]))
    c.drawPath(hp["arm"], pa)
    ps = skia.Paint(AntiAlias=True)
    ps.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(0, -220), skia.Point(0, 260)], [col("#5AB2FF"), col(sleeve), col("#1259A8")], [0, 0.5, 1]))
    c.drawPath(hp["sleeve"], ps)
    c.drawPath(hp["cuff"], P("#0E4A8C", 1, stroke=10))
    # stripe on the sleeve (Coway uniform feel)
    c.drawPath(skia.Path().moveTo(640, -120).cubicTo(628, -40, 632, 90, 656, 178), P("#FFFFFF", 0.55, stroke=8))
    # palm
    pp = skia.Paint(AntiAlias=True)
    pp.setShader(skia.GradientShader.MakeRadial(skia.Point(250, -30), 230,
                                                [col(skin_l), col(skin), col(skin_d)], [0, 0.55, 1]))
    c.drawPath(hp["palm"], pp)
    c.drawPath(hp["kn"], P(skin_d, 0.8, stroke=5))
    # marker under the fingers
    c.drawPath(hp["tip"], P(ink))
    pb = skia.Paint(AntiAlias=True)
    pb.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(0, -17), skia.Point(0, 17)], [col("#5A5F6B"), col("#23262D"), col("#0E1014")], [0, 0.4, 1]))
    c.drawPath(hp["body"], pb)
    c.drawPath(skia.Path().moveTo(62, -9).lineTo(292, -9), P("#FFFFFF", 0.25, stroke=4))
    c.drawPath(hp["collar"], P(ink))
    c.drawPath(skia.Path().moveTo(30, -8).lineTo(54, -8), P("#FFFFFF", 0.35, stroke=3))
    # thumb and index finger on top
    c.drawPath(hp["thumb"], P(skin))
    c.drawPath(hp["thumb"], P(skin_d, 0.7, stroke=3))
    pi = skia.Paint(AntiAlias=True)
    pi.setShader(skia.GradientShader.MakeLinear(
        [skia.Point(0, -64), skia.Point(0, 4)], [col(skin_l), col(skin)]))
    c.drawPath(hp["index"], pi)
    c.drawPath(hp["index"], P(skin_d, 0.7, stroke=3))
    c.drawPath(hp["nail"], P("#FBE0CF"))
    c.drawPath(hp["nail"], P(skin_d, 0.6, stroke=2))
    c.restore()
