#!/usr/bin/env python3
"""Draw the illustrated hand holding a black marker (vector, made with Skia).

    python3 video/hand.py  ->  video/hand.png  (+ tip anchor in video/hand.json)
The marker tip is the anchor: render.py places that pixel on the pen position.
"""
import json
import math
import os

import skia

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1500, 1700
TIP = (70, 70)           # where the marker tip lands in the image
SCALE = 1.15
ANGLE = 34               # marker axis, degrees below horizontal (body goes down-right)

SKIN = skia.Color(240, 190, 150)
SKIN_LT = skia.Color(250, 210, 175)
SKIN_DK = skia.Color(206, 146, 108)
LINE = skia.Color(170, 108, 76)


def paint(color, style=skia.Paint.kFill_Style, w=0, blur=0, shader=None):
    p = skia.Paint(AntiAlias=True, Color=color, Style=style, StrokeWidth=w,
                   StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if shader is not None:
        p.setShader(shader)
    return p


def lin(p0, p1, cols, pos=None):
    return skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)], cols, pos)


def blob(pts):
    """Smooth closed path through points (Catmull-Rom -> cubic)."""
    n = len(pts)
    path = skia.Path()
    path.moveTo(*pts[0])
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        path.cubicTo(*c1, *c2, *p2)
    path.close()
    return path


def capsule(x0, y0, x1, y1, r0, r1):
    """Rounded limb from (x0,y0) radius r0 to (x1,y1) radius r1."""
    a = math.atan2(y1 - y0, x1 - x0)
    nx, ny = -math.sin(a), math.cos(a)
    path = skia.Path()
    path.moveTo(x0 + nx * r0, y0 + ny * r0)
    path.lineTo(x1 + nx * r1, y1 + ny * r1)
    path.arcTo(skia.Rect(x1 - r1, y1 - r1, x1 + r1, y1 + r1), math.degrees(a) + 90, -180, False)
    path.lineTo(x0 - nx * r0, y0 - ny * r0)
    path.arcTo(skia.Rect(x0 - r0, y0 - r0, x0 + r0, y0 + r0), math.degrees(a) - 90, -180, False)
    path.close()
    return path


def skin_fill(c, path, light_side=(0, -1)):
    b = path.getBounds()
    cx, cy = b.centerX(), b.centerY()
    r = max(b.width(), b.height()) / 2
    p0 = (cx + light_side[0] * r, cy + light_side[1] * r)
    p1 = (cx - light_side[0] * r, cy - light_side[1] * r)
    c.drawPath(path, paint(SKIN, shader=lin(p0, p1, [SKIN_LT, SKIN, SKIN_DK], [0, 0.45, 1])))
    c.drawPath(path, paint(LINE, skia.Paint.kStroke_Style, 2.2))


def draw(c):
    # local frame: marker axis along +x, tip at origin; +y is the side nearer the viewer's lower-left
    c.translate(*TIP)
    c.rotate(ANGLE)
    c.scale(SCALE, SCALE)
    # forearm: leaves the wrist ~16 deg steeper than the marker and runs off-frame
    a = math.radians(16)
    skin_fill(c, capsule(420, 40, 420 + 1500 * math.cos(a), 40 + 1500 * math.sin(a), 122, 150), (0.25, -1))
    # marker
    body = skia.RRect.MakeRectXY(skia.Rect(58, -24, 440, 24), 12, 12)
    c.drawRRect(body, paint(skia.Color(24, 24, 26),
                            shader=lin((0, -24), (0, 24), [skia.Color(70, 70, 74), skia.Color(28, 28, 30),
                                                          skia.Color(10, 10, 12)], [0, 0.35, 1])))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(80, -17, 430, -11), 3, 3), paint(skia.Color(255, 255, 255, 40)))
    cone = skia.Path()
    cone.moveTo(58, -20)
    cone.lineTo(16, -8)
    cone.lineTo(16, 8)
    cone.lineTo(58, 20)
    cone.close()
    c.drawPath(cone, paint(skia.Color(40, 40, 42), shader=lin((0, -20), (0, 20), [skia.Color(95, 95, 98),
                                                                              skia.Color(30, 30, 32)])))
    c.drawRect(skia.Rect(52, -22, 62, 22), paint(skia.Color(120, 120, 124)))
    nib = skia.Path()
    nib.moveTo(18, -7)
    nib.lineTo(2, -3)
    nib.quadTo(-2, 0, 2, 3)
    nib.lineTo(18, 7)
    nib.close()
    c.drawPath(nib, paint(skia.Color(15, 15, 18)))
    # back of the hand (fist)
    palm = blob([(185, -78), (270, -122), (390, -118), (480, -60), (500, 70), (440, 165), (300, 185), (200, 120)])
    skin_fill(c, palm, (0, -1))
    for x, y in [(285, -100), (335, -106), (385, -98)]:
        c.drawArc(skia.Rect(x - 20, y - 6, x + 20, y + 14), 200, 120, False, paint(SKIN_DK, skia.Paint.kStroke_Style, 2))
    # curled ring + little fingers under the fist
    for (x0, y0, x1, y1, r) in [(350, 150, 255, 120, 29), (410, 165, 320, 160, 25)]:
        skin_fill(c, capsule(x0, y0, x1, y1, r, r - 2), (0, -1))
    # middle finger supporting the marker from below
    skin_fill(c, capsule(330, 95, 205, 52, 31, 26), (0, -1))
    # thumb: pad pressing the near side of the marker
    skin_fill(c, capsule(360, 60, 185, 28, 38, 27), (0, -1))
    c.drawOval(skia.Rect(178, 10, 214, 40), paint(skia.Color(250, 222, 205)))
    c.drawOval(skia.Rect(178, 10, 214, 40), paint(LINE, skia.Paint.kStroke_Style, 1.6))
    c.drawArc(skia.Rect(250, 20, 290, 62), 250, 90, False, paint(SKIN_DK, skia.Paint.kStroke_Style, 2))
    # index finger lying along the top of the marker
    skin_fill(c, capsule(330, -88, 150, -26, 34, 26), (0, -1))
    c.drawOval(skia.Rect(140, -46, 176, -16), paint(skia.Color(250, 222, 205)))
    c.drawOval(skia.Rect(140, -46, 176, -16), paint(LINE, skia.Paint.kStroke_Style, 1.6))
    c.drawArc(skia.Rect(232, -76, 262, -38), 120, 120, False, paint(SKIN_DK, skia.Paint.kStroke_Style, 2))


def main():
    surf = skia.Surface(W, H)
    c = surf.getCanvas()
    c.clear(skia.Color(0, 0, 0, 0))
    draw(c)
    surf.makeImageSnapshot().save(os.path.join(HERE, "hand.png"), skia.kPNG)
    json.dump({"tip": TIP}, open(os.path.join(HERE, "hand.json"), "w"))
    print("hand -> video/hand.png")


if __name__ == "__main__":
    main()
