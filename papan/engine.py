"""Whiteboard engine: elements that get written/drawn over time on pages of one big board.

Every element knows when it starts, how long the pen takes on it, where the pen tip is while it
draws, how to draw itself at time t, and which sound it makes. timeline.py builds the board from
these; render.py draws it; sound.py places the SFX from the same list.
"""
import math

import skia

from gfx import (INK, P, WHITE, clamp, col, eo, eob, font, partial, path_point, pop, prog, rrect, text, tw,
                 wobble, HILITE)

PW, PH = 1080, 1400     # one page of the board (content area shown on screen)
GAPX, GAPY = 160, 300
COLS, ROWS = 3, 4
SCREEN_TOP = 110        # page top sits here on screen when the camera is on it
BOARD_W = COLS * PW + (COLS - 1) * GAPX
BOARD_H = ROWS * PH + (ROWS - 1) * GAPY


def page_origin(i):
    """Pages run in a snake (left->right, then right->left) so the camera always pans to a neighbour."""
    r, k = divmod(i, COLS)
    cc = k if r % 2 == 0 else COLS - 1 - k
    return cc * (PW + GAPX), r * (PH + GAPY)


class El:
    pen = True          # the hand draws this element
    hard = False        # louder scribble
    sound = None        # extra SFX at the end of the stroke / on appear
    sound_at = "end"

    def __init__(self, t0, dur):
        self.t0, self.dur = t0, dur
        self.page = None

    @property
    def t1(self):
        return self.t0 + self.dur

    def f(self, t):
        return clamp((t - self.t0) / self.dur) if self.dur > 0 else float(t >= self.t0)

    def pen_at(self, f):  # page-local
        return 0, 0

    def draw(self, c, t):
        pass

    def sounds(self):
        out = []
        if self.pen and self.dur > 0.05:
            out.append((self.t0, "write", (self.dur, self.hard)))
        if self.sound:
            out.append((self.t1 if self.sound_at == "end" else self.t0, self.sound, None))
        return out


class Text(El):
    """Handwritten text, revealed left to right as the pen moves."""

    def __init__(self, t0, x, y, s, size=64, colr=INK, fnt="hand", align="c", dur=None, cps=17.0,
                 sound=None, hard=False, rot=0.0):
        n = len(s.replace(" ", ""))
        super().__init__(t0, dur if dur is not None else clamp(n / cps, 0.22, 1.6))
        self.x, self.y, self.s, self.size, self.colr, self.fnt, self.align = x, y, s, size, colr, fnt, align
        self.w = tw(s, size, fnt)
        self.left = x - self.w / 2 if align == "c" else (x if align == "l" else x - self.w)
        self.sound, self.hard, self.rot = sound, hard, rot

    def pen_at(self, f):
        px = self.left + self.w * f
        wig = math.sin(f * len(self.s) * 2.2 * math.pi) * self.size * 0.16
        return px, self.y + wig + self.size * 0.05

    def draw(self, c, t):
        f = self.f(t)
        if f <= 0:
            return
        c.save()
        if self.rot:
            c.translate(self.x, self.y)
            c.rotate(self.rot)
            c.translate(-self.x, -self.y)
        if f < 1:
            c.clipRect(skia.Rect.MakeLTRB(self.left - 40, self.y - self.size * 1.2,
                                          self.left + self.w * f + 2, self.y + self.size * 1.2))
        text(c, self.s, self.x, self.y, self.size, self.colr, self.fnt, align=self.align)
        c.restore()


class Stroke(El):
    """Any line drawing, revealed along its path."""

    def __init__(self, t0, path, colr=INK, width=7, dur=None, sound=None, wob=1.4, seed=0, fill=None,
                 hard=False, speed=1100.0):
        path = wobble(path, wob, seed) if wob else path
        L = sum_len(path)
        super().__init__(t0, dur if dur is not None else clamp(L / speed, 0.18, 1.6))
        self.path, self.colr, self.width, self.sound, self.fill, self.hard = path, colr, width, sound, fill, hard

    def pen_at(self, f):
        return path_point(self.path, f)

    def draw(self, c, t):
        f = self.f(t)
        if f <= 0:
            return
        if self.fill and f >= 1:
            a = eo(prog(t, self.t1, 0.25))
            c.drawPath(self.path, P(self.fill, a))
        c.drawPath(partial(self.path, eo(f) if not self.pen else f), P(self.colr, 1, stroke=self.width))


class Highlight(El):
    """Highlighter swipe behind text (drawn before text on the page)."""
    pen = False
    layer = -1

    def __init__(self, t0, x0, y, x1, h=56, colr="y", dur=0.32, rot=-1.2):
        super().__init__(t0, dur)
        self.x0, self.y, self.x1, self.h, self.colr, self.rot = x0, y, x1, h, colr, rot
        self.sound = "bubble"
        self.sound_at = "start"

    def draw(self, c, t):
        f = self.f(t)
        if f <= 0:
            return
        f = eo(f)
        c.save()
        c.translate((self.x0 + self.x1) / 2, self.y)
        c.rotate(self.rot)
        w = (self.x1 - self.x0)
        rrect(c, -w / 2, -self.h / 2, w * f, self.h, self.h * 0.3, P(HILITE.get(self.colr, self.colr), 0.85))
        c.restore()


class Image(El):
    """A product photo stuck on the board like a polaroid with tape."""
    pen = False

    def __init__(self, t0, img, x, y, h, rot=-3.0, frame=True, tape=True, glow=None, dim_t=None):
        super().__init__(t0, 0.45)
        self.img, self.x, self.y, self.h, self.rot, self.frame, self.tape = img, x, y, h, rot, frame, tape
        self.glow = glow
        self.dim_t = dim_t
        self.sound = "pop"
        self.sound_at = "start"

    def sounds(self):
        out = [(self.t0, "pop", None)]
        if self.tape:
            out.append((self.t0 + 0.28, "tape", None))
        return out

    def draw(self, c, t):
        if t < self.t0:
            return
        s = pop(t, self.t0, 0.45)
        bob = math.sin((t - self.t0) * 1.6) * 1.2
        img = self.img
        h = self.h
        w = img.width() * h / img.height()
        c.save()
        c.translate(self.x, self.y)
        c.rotate(self.rot + bob * 0.6 + (1 - min(1, s)) * 12)
        c.scale(s, s)
        if self.glow:
            gp = skia.Paint(AntiAlias=True)
            gp.setShader(skia.GradientShader.MakeRadial(skia.Point(0, 0), h * 0.85,
                                                        [col(self.glow, 0.55), col(self.glow, 0)]))
            c.drawCircle(0, 0, h * 0.85, gp)
        if self.frame:
            pad, bot = 22, 70
            rrect(c, -w / 2 - pad + 8, -h / 2 - pad + 14, w + 2 * pad, h + pad + bot, 10, P("#2B1B3D", 0.22, blur=14))
            rrect(c, -w / 2 - pad, -h / 2 - pad, w + 2 * pad, h + pad + bot, 10, P(WHITE))
            rrect(c, -w / 2, -h / 2, w, h, 4, P("#F3F1F6"))
        p = skia.Paint(AntiAlias=True)
        if self.dim_t is not None and t >= self.dim_t:
            k = eo(prog(t, self.dim_t, 0.4))
            m = 1 - 0.75 * k
            r = 0.3 * k
            mat = [m + r * 0.3, r * 0.59, r * 0.11, 0, 0,
                   r * 0.3, m + r * 0.59, r * 0.11, 0, 0,
                   r * 0.3, r * 0.59, m + r * 0.11, 0, 0,
                   0, 0, 0, 1, 0]
            p.setColorFilter(skia.ColorFilters.Matrix(mat))
        c.drawImageRect(img, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h),
                        skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), p)
        if self.tape:
            ta = eo(prog(t, self.t0 + 0.25, 0.2))
            c.save()
            c.translate(0, -h / 2 - 22)
            c.rotate(4)
            rrect(c, -70, -20, 140 * ta, 40, 3, P("#FFE27A", 0.82))
            c.restore()
        c.restore()


class Stamp(El):
    """Rubber stamp slammed on the board."""
    pen = False

    def __init__(self, t0, x, y, s, colr, size=70, rot=-8, w=None):
        super().__init__(t0, 0.3)
        self.x, self.y, self.s, self.colr, self.size, self.rot = x, y, s, colr, size, rot
        self.w = w or tw(s, size, "brush") + 70
        self.sound = "stamp"
        self.sound_at = "end"

    def sounds(self):
        return [(self.t0 + 0.16, "stamp", None)]

    def draw(self, c, t):
        if t < self.t0:
            return
        k = prog(t, self.t0, 0.2)
        sc = 2.2 - 1.2 * eo(k)
        a = k
        c.save()
        c.translate(self.x, self.y)
        c.rotate(self.rot)
        c.scale(sc, sc)
        h = self.size * 1.35
        c.saveLayerAlpha(None, int(255 * a))
        rrect(c, -self.w / 2, -h / 2, self.w, h, 16, P(self.colr, 1, stroke=8))
        rrect(c, -self.w / 2 + 12, -h / 2 + 12, self.w - 24, h - 24, 10, P(self.colr, 0.6, stroke=3))
        text(c, self.s, 0, 2, self.size, self.colr, "brush")
        c.restore()
        c.restore()
        # dust puff
        if t > self.t0 + 0.16:
            q = prog(t, self.t0 + 0.16, 0.5)
            for i in range(10):
                ang = i * 36 + 10
                r = 30 + 150 * eo(q)
                cx = self.x + math.cos(math.radians(ang)) * (self.w / 2 * 0.9 + r * 0.4)
                cy = self.y + math.sin(math.radians(ang)) * (h * 0.5 + r * 0.25)
                c.drawCircle(cx, cy, 6 * (1 - q), P(self.colr, 0.5 * (1 - q)))


class Sparkle(El):
    pen = False

    def __init__(self, t0, x, y, r=90, colr="#FFC21A", n=6, sound="sparkle"):
        super().__init__(t0, 0.8)
        self.x, self.y, self.r, self.colr, self.n = x, y, r, colr, n
        self.sound, self.sound_at = sound, "start"

    def draw(self, c, t):
        if not (self.t0 <= t < self.t0 + 0.9):
            return
        q = prog(t, self.t0, 0.85)
        for i in range(self.n):
            ang = math.radians(i * 360 / self.n + 15)
            rr = self.r * (0.5 + 0.7 * eo(q))
            sx, sy = self.x + math.cos(ang) * rr, self.y + math.sin(ang) * rr
            sz = 18 * math.sin(math.pi * q) * (0.8 + 0.4 * (i % 2))
            star(c, sx, sy, sz, self.colr, 1.0)


class Pulse(El):
    """Not drawn: scales/pulses another element (used for emphasis)."""
    pen = False

    def __init__(self, t0):
        super().__init__(t0, 0.4)


def star(c, x, y, r, colr, a=1.0, rot=0):
    if r <= 0.5 or a <= 0.01:
        return
    p = skia.Path()
    for i in range(8):
        ang = math.radians(rot + i * 45)
        rr = r if i % 2 == 0 else r * 0.3
        px, py = x + math.cos(ang) * rr, y + math.sin(ang) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    c.drawPath(p, P(colr, a))


def sum_len(path):
    pm = skia.PathMeasure(path, False)
    L = 0
    while True:
        L += pm.getLength()
        if not pm.nextContour():
            break
    return L


class Page:
    def __init__(self, idx, tint, t_in, t_out=None):
        self.idx, self.tint, self.t_in, self.t_out = idx, tint, t_in, t_out
        self.els = []
        self.ox, self.oy = page_origin(idx)

    def add(self, *els):
        for e in els:
            e.page = self
            self.els.append(e)
        return els[0] if len(els) == 1 else els

    def draw(self, c, t):
        c.save()
        c.translate(self.ox, self.oy)
        for e in sorted(self.els, key=lambda e: getattr(e, "layer", 0)):
            if t >= e.t0:
                e.draw(c, t)
        c.restore()


# ------------------------------------------------------------------ path builders (page-local)
def rect_path(x, y, w, h, r=10):
    p = skia.Path()
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r))
    return p


def line_path(*pts):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    return p


def underline_path(x0, x1, y, curve=6):
    return skia.Path().moveTo(x0, y).quadTo((x0 + x1) / 2, y + curve, x1, y - 2)


def circle_path(cx, cy, rx, ry, turns=1.08, start=-100):
    p = skia.Path()
    n = 80
    for i in range(n + 1):
        a = math.radians(start + 360 * turns * i / n)
        k = 1 + 0.04 * math.sin(i * 0.3)
        x, y = cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k
        p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
    return p


def check_path(x, y, s):
    return skia.Path().moveTo(x - 0.5 * s, y).lineTo(x - 0.12 * s, y + 0.38 * s).lineTo(x + 0.6 * s, y - 0.45 * s)


def cross_path(x, y, s):
    p = skia.Path().moveTo(x - s / 2, y - s / 2).lineTo(x + s / 2, y + s / 2)
    p.moveTo(x + s / 2, y - s / 2).lineTo(x - s / 2, y + s / 2)
    return p


def arrow_path(x0, y0, x1, y1, head=26, bend=0.0):
    p = skia.Path()
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L
    cx, cy = mx + nx * bend * L, my + ny * bend * L
    p.moveTo(x0, y0).quadTo(cx, cy, x1, y1)
    ang = math.atan2(y1 - cy, x1 - cx)
    for s in (1, -1):
        a = ang + math.pi - s * 0.5
        p.moveTo(x1, y1).lineTo(x1 + math.cos(a) * head, y1 + math.sin(a) * head)
    return p
