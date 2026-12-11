"""Doodle icons as skia paths (page-local coordinates). Each returns one path (many contours)."""
import math

import skia


def _p():
    return skia.Path()


def oval(p, cx, cy, rx, ry):
    p.addOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry))
    return p


def arc(p, cx, cy, rx, ry, a0, a1, n=24, move=True):
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        x, y = cx + math.cos(a) * rx, cy + math.sin(a) * ry
        if i == 0 and move:
            p.moveTo(x, y)
        else:
            p.lineTo(x, y)
    return p


def person(x, fy, h, pose="stand"):
    """Stick figure standing on (x, fy), height h."""
    p = _p()
    r = h * 0.13
    if pose == "lie":
        # lying on its back, head on the left
        y = fy - r
        oval(p, x - h * 0.42, y - r * 0.2, r, r)
        p.moveTo(x - h * 0.42 + r, y).lineTo(x + h * 0.12, y)
        p.moveTo(x + h * 0.12, y).lineTo(x + h * 0.42, y - h * 0.02)
        p.moveTo(x + h * 0.12, y).lineTo(x + h * 0.40, y + h * 0.05)
        p.moveTo(x - h * 0.18, y).lineTo(x - h * 0.02, y - h * 0.14).lineTo(x + h * 0.08, y - h * 0.10)
        # closed eyes and a small smile
        p.moveTo(x - h * 0.46, y - r * 0.4).lineTo(x - h * 0.41, y - r * 0.4)
        p.moveTo(x - h * 0.40, y + r * 0.3).quadTo(x - h * 0.37, y + r * 0.55, x - h * 0.34, y + r * 0.2)
        return p
    if pose == "sit":
        hip = (x - h * 0.05, fy - h * 0.38)
        neck = (x - h * 0.08, fy - h * 0.72)
        oval(p, neck[0], neck[1] - r, r, r)
        p.moveTo(*neck).lineTo(*hip)
        p.moveTo(*hip).lineTo(x + h * 0.25, hip[1]).lineTo(x + h * 0.25, fy)
        p.moveTo(neck[0], neck[1] + h * 0.08).lineTo(x + h * 0.15, fy - h * 0.48)
        # chair under it
        p.moveTo(x - h * 0.22, fy - h * 0.82).lineTo(x - h * 0.22, fy)
        p.moveTo(x - h * 0.22, fy - h * 0.34).lineTo(x + h * 0.32, fy - h * 0.34).lineTo(x + h * 0.32, fy)
        p.moveTo(neck[0] - r * 0.4, neck[1] - r * 1.1).lineTo(neck[0] - r * 0.1, neck[1] - r * 1.1)
        p.moveTo(neck[0] + r * 0.2, neck[1] - r * 1.1).lineTo(neck[0] + r * 0.5, neck[1] - r * 1.1)
        p.moveTo(neck[0] - r * 0.3, neck[1] - r * 0.6).quadTo(neck[0], neck[1] - r * 0.3, neck[0] + r * 0.4, neck[1] - r * 0.6)
        return p
    tilt = {"tired": 0.10, "stand": 0.0, "happy": 0.0}.get(pose, 0)
    hip = (x, fy - h * 0.42)
    neck = (x + h * tilt * 0.6, fy - h * 0.74)
    head = (neck[0] + h * tilt * 0.6, neck[1] - r * 1.05)
    oval(p, head[0], head[1], r, r)
    if pose == "tired":
        p.moveTo(*neck).quadTo(x + h * 0.1, fy - h * 0.6, *hip)
    else:
        p.moveTo(*neck).lineTo(*hip)
    # legs
    if pose == "tired":
        p.moveTo(*hip).lineTo(x - h * 0.06, fy - h * 0.2).lineTo(x - h * 0.12, fy)
        p.moveTo(*hip).lineTo(x + h * 0.08, fy - h * 0.2).lineTo(x + h * 0.12, fy)
    else:
        p.moveTo(*hip).lineTo(x - h * 0.16, fy)
        p.moveTo(*hip).lineTo(x + h * 0.16, fy)
    sh = (neck[0] - h * 0.01, neck[1] + h * 0.07)
    if pose == "happy":
        p.moveTo(*sh).lineTo(x - h * 0.22, neck[1] - h * 0.16)
        p.moveTo(*sh).lineTo(x + h * 0.22, neck[1] - h * 0.16)
    elif pose == "thumbs":
        p.moveTo(*sh).lineTo(x - h * 0.2, fy - h * 0.45)
        p.moveTo(*sh).lineTo(x + h * 0.18, neck[1] + h * 0.02).lineTo(x + h * 0.2, neck[1] - h * 0.1)
        p.moveTo(x + h * 0.2, neck[1] - h * 0.1).lineTo(x + h * 0.2, neck[1] - h * 0.17)
    elif pose == "tired":
        p.moveTo(*sh).quadTo(x - h * 0.12, fy - h * 0.5, x - h * 0.1, fy - h * 0.3)
        p.moveTo(*sh).quadTo(x + h * 0.22, fy - h * 0.5, x + h * 0.2, fy - h * 0.3)
    else:
        p.moveTo(*sh).lineTo(x - h * 0.2, fy - h * 0.45)
        p.moveTo(*sh).lineTo(x + h * 0.2, fy - h * 0.45)
    hx, hy = head
    if pose == "tired":
        # half-closed eyes and a wobbly frown
        p.moveTo(hx - r * 0.55, hy - r * 0.15).lineTo(hx - r * 0.15, hy - r * 0.05)
        p.moveTo(hx + r * 0.15, hy - r * 0.05).lineTo(hx + r * 0.55, hy - r * 0.15)
        p.moveTo(hx - r * 0.4, hy + r * 0.55).quadTo(hx, hy + r * 0.2, hx + r * 0.4, hy + r * 0.55)
    else:
        p.moveTo(hx - r * 0.4, hy - r * 0.25).lineTo(hx - r * 0.4, hy - r * 0.05)
        p.moveTo(hx + r * 0.4, hy - r * 0.25).lineTo(hx + r * 0.4, hy - r * 0.05)
        p.moveTo(hx - r * 0.5, hy + r * 0.25).quadTo(hx, hy + r * 0.85, hx + r * 0.5, hy + r * 0.25)
    return p


def cloud(cx, cy, rx, ry, bumps=9):
    p = _p()
    pts = []
    for i in range(bumps):
        a = math.radians(-90 + i * 360 / bumps)
        pts.append((cx + math.cos(a) * rx, cy + math.sin(a) * ry))
    p.moveTo(*pts[0])
    for i in range(bumps):
        a0 = pts[i]
        a1 = pts[(i + 1) % bumps]
        mx, my = (a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2
        dx, dy = mx - cx, my - cy
        L = math.hypot(dx, dy) or 1
        k = 0.42 * math.hypot(a1[0] - a0[0], a1[1] - a0[1])
        p.quadTo(mx + dx / L * k, my + dy / L * k, *a1)
    p.close()
    return p


def thought(cx, cy, rx, ry, fx, fy):
    p = cloud(cx, cy, rx, ry)
    for i, k in enumerate((0.25, 0.5, 0.72)):
        x = fx + (cx - rx * 0.55 - fx) * k
        y = fy + (cy + ry * 0.75 - fy) * k
        rr = 9 + 9 * i
        oval(p, x, y, rr, rr)
    return p


def chair(x, y, s=1.0):
    """Massage chair line doodle centred on (x, y), ~220*s wide."""
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.moveTo(*S(-70, -120)).cubicTo(*S(-110, -60), *S(-95, 20), *S(-40, 40))
    p.lineTo(*S(60, 40)).cubicTo(*S(100, 40), *S(110, 70), *S(120, 95))
    p.lineTo(*S(70, 110)).lineTo(*S(30, 70)).lineTo(*S(-45, 70))
    p.cubicTo(*S(-120, 60), *S(-140, -40), *S(-110, -110))
    p.cubicTo(*S(-100, -135), *S(-80, -135), *S(-70, -120))
    # headrest + armrest
    p.moveTo(*S(-95, -95)).quadTo(*S(-60, -105), *S(-58, -80))
    p.moveTo(*S(-60, 0)).lineTo(*S(30, 0)).quadTo(*S(45, 5), *S(40, 22))
    # base
    p.moveTo(*S(-60, 70)).lineTo(*S(-80, 120)).lineTo(*S(60, 120)).lineTo(*S(40, 75))
    # little massage rollers
    for k in (-80, -60, -40):
        oval(p, *S(-92, k + 20), 5 * s, 5 * s)
    return p


def old_chair(x, y, s=1.0):
    p = chair(x, y, s)
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    # cracks and a spring poking out
    p.moveTo(*S(-100, -40)).lineTo(*S(-85, -25)).lineTo(*S(-98, -10)).lineTo(*S(-84, 5))
    p.moveTo(*S(20, 40)).lineTo(*S(25, 25)).lineTo(*S(35, 32)).lineTo(*S(40, 15))
    for i in range(4):
        arc(p, x + 70 * s, y - (20 + i * 12) * s, 10 * s, 6 * s, 0, 360, 16)
    return p


def tag(x, y, s=1.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.moveTo(*S(-150, -55)).lineTo(*S(90, -55)).lineTo(*S(150, 0)).lineTo(*S(90, 55)).lineTo(*S(-150, 55)).close()
    oval(p, *S(95, 0), 12 * s, 12 * s)
    p.moveTo(*S(107, 0)).quadTo(*S(150, -40), *S(180, -80))
    return p


def spiral(x, y, r, turns=2.5):
    p = _p()
    n = 60
    for i in range(n + 1):
        k = i / n
        a = k * turns * 2 * math.pi
        rr = r * k
        px, py = x + math.cos(a) * rr, y + math.sin(a) * rr * 0.7
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    return p


def banknote(x, y, w=200, h=110):
    p = _p()
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - w / 2, y - h / 2, w, h), 10, 10))
    oval(p, x, y, h * 0.28, h * 0.28)
    for sx in (-1, 1):
        p.moveTo(x + sx * w * 0.36, y - h * 0.3).lineTo(x + sx * w * 0.36, y - h * 0.12)
    p.moveTo(x - 10, y - 8).lineTo(x + 10, y - 8)
    return p


def calendar(x, y, s=1.0, mark=None):
    p = _p()
    w, h = 160 * s, 150 * s
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - w / 2, y - h / 2, w, h), 14 * s, 14 * s))
    p.moveTo(x - w / 2, y - h / 2 + 40 * s).lineTo(x + w / 2, y - h / 2 + 40 * s)
    for k in (-0.25, 0.25):
        p.moveTo(x + k * w, y - h / 2 - 16 * s).lineTo(x + k * w, y - h / 2 + 14 * s)
    if mark is None:
        for r in range(3):
            for cc in range(4):
                cx = x - w / 2 + (cc + 0.75) * w / 4.6
                cy = y - h / 2 + 62 * s + r * 30 * s
                oval(p, cx + 6 * s, cy, 4 * s, 4 * s)
    return p


def piggy(x, y, s=1.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    oval(p, x, y, 105 * s, 75 * s)
    p.moveTo(*S(-30, -68)).lineTo(*S(-10, -105)).lineTo(*S(10, -72))
    oval(p, *S(108, 0), 22 * s, 28 * s)
    oval(p, *S(104, -6), 4 * s, 6 * s)
    oval(p, *S(112, 8), 4 * s, 6 * s)
    p.moveTo(*S(-20, -50)).lineTo(*S(30, -50))
    oval(p, *S(55, -25), 6 * s, 6 * s)
    for a in (-60, -10, 40, 80):
        p.moveTo(*S(a, 65)).lineTo(*S(a, 100))
    p.moveTo(*S(-105, -10)).cubicTo(*S(-140, -40), *S(-150, 10), *S(-125, 5))
    # coin dropping in
    oval(p, *S(5, -140), 22 * s, 22 * s)
    p.moveTo(*S(5, -152)).lineTo(*S(5, -128))
    return p


def wrench(x, y, s=1.0, rot=-40):
    p = _p()
    m = skia.Matrix()
    m.setRotate(rot)
    p.moveTo(-14, -90).lineTo(-14, 60).quadTo(-14, 78, 0, 78).quadTo(14, 78, 14, 60).lineTo(14, -90)
    arc(p, 0, -112, 34, 34, 70, 110 + 290, 24, move=False)
    p.close()
    p.transform(m)
    m2 = skia.Matrix()
    m2.setScaleTranslate(s, s, x, y)
    p.transform(m2)
    return p


def drops(x, y, s=1.0, n=3):
    p = _p()
    for i in range(n):
        dx, dy = (i - (n - 1) / 2) * 36 * s, (i % 2) * 22 * s
        cx, cy = x + dx, y + dy
        p.moveTo(cx, cy - 22 * s).quadTo(cx + 15 * s, cy, cx + 12 * s, cy + 8 * s)
        arc(p, cx, cy + 8 * s, 12 * s, 12 * s, 0, 180, 12, move=False)
        p.quadTo(cx - 15 * s, cy, cx, cy - 22 * s)
    return p


def smudge(x, y, s=1.0):
    p = _p()
    n = 14
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        r = (60 + 18 * math.sin(a * 3) + 10 * math.cos(a * 5)) * s
        px, py = x + math.cos(a) * r, y + math.sin(a) * r * 0.75
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    for dx, dy, r in ((80, -40, 12), (-85, 35, 9), (70, 50, 7)):
        oval(p, x + dx * s, y + dy * s, r * s, r * s)
    return p


def stink(x, y, s=1.0):
    p = _p()
    for k in (-50, 0, 50):
        for i in range(30):
            yy = y + 70 * s - i * 5 * s
            xx = x + k * s + math.sin(i * 0.45) * 14 * s
            p.moveTo(xx, yy) if i == 0 else p.lineTo(xx, yy)
    return p


def gear(x, y, r=70, teeth=8, cross=True):
    p = _p()
    n = teeth * 4
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        rr = r if (i // 2) % 2 == 0 else r * 0.78
        px, py = x + math.cos(a) * rr, y + math.sin(a) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    oval(p, x, y, r * 0.32, r * 0.32)
    return p


def phone(x, y, s=1.0):
    p = _p()
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - 60 * s, y - 105 * s, 120 * s, 210 * s), 20 * s, 20 * s))
    p.moveTo(x - 20 * s, y - 88 * s).lineTo(x + 20 * s, y - 88 * s)
    oval(p, x, y + 82 * s, 9 * s, 9 * s)
    for k in (1, 2):
        arc(p, x + 60 * s, y - 70 * s, 26 * k * s, 26 * k * s, -70, 10, 10)
        arc(p, x - 60 * s, y - 70 * s, 26 * k * s, 26 * k * s, 170, 250, 10)
    return p


def bulb(x, y, s=1.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.moveTo(*S(-30, 50)).cubicTo(*S(-35, 20), *S(-75, -5), *S(-70, -50))
    p.cubicTo(*S(-65, -110), *S(65, -110), *S(70, -50))
    p.cubicTo(*S(75, -5), *S(35, 20), *S(30, 50)).close()
    p.moveTo(*S(-28, 68)).lineTo(*S(28, 68))
    p.moveTo(*S(-22, 86)).lineTo(*S(22, 86))
    p.moveTo(*S(-14, 50)).lineTo(*S(-10, 0)).lineTo(*S(0, 15)).lineTo(*S(10, 0)).lineTo(*S(14, 50))
    for a in range(-160, 1, 40):
        ra = math.radians(a)
        p.moveTo(x + math.cos(ra) * 100 * s, y - 45 * s + math.sin(ra) * 100 * s)
        p.lineTo(x + math.cos(ra) * 130 * s, y - 45 * s + math.sin(ra) * 130 * s)
    return p


def scale(x, y, s=1.0, tilt=0.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.moveTo(*S(0, -150)).lineTo(*S(0, 150))
    p.moveTo(*S(-90, 150)).lineTo(*S(90, 150))
    dy = 30 * tilt
    p.moveTo(*S(-260, -110 + dy)).lineTo(*S(260, -110 - dy))
    oval(p, *S(0, -160), 12 * s, 12 * s)
    for sx, d in ((-1, dy), (1, -dy)):
        cx = 260 * sx
        p.moveTo(*S(cx, -110 + d)).lineTo(*S(cx - 70, 0 + d))
        p.moveTo(*S(cx, -110 + d)).lineTo(*S(cx + 70, 0 + d))
        p.moveTo(*S(cx - 90, 0 + d)).quadTo(*S(cx, 55 + d), *S(cx + 90, 0 + d)).close()
    return p


def heart(x, y, s=60):
    p = _p()
    for i in range(61):
        u = i / 60 * 2 * math.pi
        hx_ = 16 * math.sin(u) ** 3
        hy_ = 13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)
        px, py = x + hx_ * s / 17, y - hy_ * s / 17 - s * 0.12
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    return p


def plane(x, y, s=1.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.moveTo(*S(-90, 0)).lineTo(*S(90, -60)).lineTo(*S(30, 70)).lineTo(*S(0, 20)).close()
    p.moveTo(*S(0, 20)).lineTo(*S(90, -60))
    p.moveTo(*S(0, 20)).lineTo(*S(-5, 60)).lineTo(*S(20, 40))
    for i in range(3):
        p.moveTo(*S(-120 - i * 40, 40 + i * 14)).lineTo(*S(-100 - i * 40, 36 + i * 14))
    return p


def calc(x, y, s=1.0):
    p = _p()
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - 60 * s, y - 80 * s, 120 * s, 160 * s), 14 * s, 14 * s))
    p.addRect(skia.Rect.MakeXYWH(x - 42 * s, y - 62 * s, 84 * s, 34 * s))
    for r in range(3):
        for cc in range(3):
            oval(p, x + (cc - 1) * 30 * s, y + 5 * s + r * 26 * s, 7 * s, 7 * s)
    return p


def vacuum(x, y, s=1.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(*S(-100, -10), 110 * s, 80 * s), 30 * s, 30 * s))
    oval(p, *S(-75, 72), 16 * s, 16 * s)
    oval(p, *S(-15, 72), 16 * s, 16 * s)
    p.moveTo(*S(5, 20)).cubicTo(*S(60, 0), *S(40, -80), *S(70, -90))
    p.lineTo(*S(90, 60))
    p.moveTo(*S(60, 62)).lineTo(*S(130, 62))
    for i in range(3):
        p.moveTo(*S(70 + i * 25, 85)).lineTo(*S(65 + i * 25, 100))
    return p


def spray(x, y, s=1.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.moveTo(*S(-40, 100)).lineTo(*S(-40, -20)).quadTo(*S(-40, -40), *S(-20, -45)).lineTo(*S(20, -45))
    p.quadTo(*S(40, -40), *S(40, -20)).lineTo(*S(40, 100)).close()
    p.moveTo(*S(-15, -45)).lineTo(*S(-15, -75)).lineTo(*S(30, -75)).lineTo(*S(50, -65))
    p.moveTo(*S(-15, -75)).lineTo(*S(-35, -60))
    for a in (-30, -10, 10):
        ra = math.radians(a)
        p.moveTo(x + 70 * s, y - 70 * s).lineTo(x + (70 + 50 * math.cos(ra)) * s, y + (-70 + 50 * math.sin(ra)) * s)
    p.moveTo(*S(-25, 20)).lineTo(*S(25, 20))
    p.moveTo(*S(-25, 45)).lineTo(*S(25, 45))
    return p


def uv_lamp(x, y, s=1.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(*S(-90, -70), 180 * s, 36 * s), 18 * s, 18 * s))
    p.moveTo(*S(0, -70)).lineTo(*S(0, -100))
    for k in range(-2, 3):
        p.moveTo(*S(k * 34, -20)).lineTo(*S(k * 50, 70))
    for k in (-1, 1):
        p.moveTo(*S(k * 95, -5)).lineTo(*S(k * 130, 50))
    return p


def peel(x, y, s=1.0):
    """Seat cushion with its cover lifted off (buka kulit)."""
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(*S(-110, 20), 220 * s, 70 * s), 20 * s, 20 * s))
    p.moveTo(*S(-110, 0)).cubicTo(*S(-60, -50), *S(40, -70), *S(100, -110))
    p.lineTo(*S(130, -70)).cubicTo(*S(60, -40), *S(-40, -10), *S(-90, 15))
    p.moveTo(*S(115, -130)).lineTo(*S(145, -160)).lineTo(*S(150, -125))
    return p


def starburst(x, y, r=150, n=14):
    p = _p()
    for i in range(2 * n + 1):
        a = math.pi * i / n - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.78
        px, py = x + math.cos(a) * rr, y + math.sin(a) * rr
        p.moveTo(px, py) if i == 0 else p.lineTo(px, py)
    p.close()
    return p


def chat(x, y, w, h):
    p = _p()
    r = 40
    L, T, R, B = x - w / 2, y - h / 2, x + w / 2, y + h / 2
    p.moveTo(L + r, T).lineTo(R - r, T).quadTo(R, T, R, T + r).lineTo(R, B - r).quadTo(R, B, R - r, B)
    p.lineTo(L + w * 0.32, B).lineTo(L + w * 0.18, B + 70).lineTo(L + w * 0.2, B).lineTo(L + r, B)
    p.quadTo(L, B, L, B - r).lineTo(L, T + r).quadTo(L, T, L + r, T).close()
    return p


def bars(x0, y_base, n=6, w=40, gap=16, h=110):
    p = _p()
    for i in range(n):
        x = x0 + i * (w + gap)
        p.moveTo(x, y_base).lineTo(x, y_base - h).lineTo(x + w, y_base - h).lineTo(x + w, y_base)
    p.moveTo(x0 - 15, y_base).lineTo(x0 + n * (w + gap) + 5, y_base)
    return p


def shield(x, y, s=1.0):
    p = _p()
    S = lambda a, b: (x + a * s, y + b * s)  # noqa: E731
    p.moveTo(*S(0, -90)).quadTo(*S(40, -65), *S(75, -65)).quadTo(*S(80, 40), *S(0, 95))
    p.quadTo(*S(-80, 40), *S(-75, -65)).quadTo(*S(-40, -65), *S(0, -90)).close()
    p.moveTo(*S(-32, 0)).lineTo(*S(-8, 26)).lineTo(*S(36, -26))
    return p


def zzz(x, y, s=1.0):
    p = _p()
    for i, k in enumerate((1.0, 0.75, 0.55)):
        cx, cy = x + i * 46 * s, y - i * 44 * s
        w = 40 * s * k
        p.moveTo(cx - w / 2, cy - w / 2).lineTo(cx + w / 2, cy - w / 2).lineTo(cx - w / 2, cy + w / 2)
        p.lineTo(cx + w / 2, cy + w / 2)
    return p


def arrow_down(x, y, h=90):
    p = _p()
    p.moveTo(x, y - h / 2).lineTo(x, y + h / 2)
    p.moveTo(x - 26, y + h / 2 - 28).lineTo(x, y + h / 2).lineTo(x + 26, y + h / 2 - 28)
    return p


def arrow_up(x, y, h=90):
    p = _p()
    p.moveTo(x, y + h / 2).lineTo(x, y - h / 2)
    p.moveTo(x - 26, y - h / 2 + 28).lineTo(x, y - h / 2).lineTo(x + 26, y - h / 2 + 28)
    return p


def circle(x, y, r):
    return oval(_p(), x, y, r, r)


def sparkles(x, y, s=1.0):
    p = _p()
    for dx, dy, r in ((0, 0, 26), (50, -40, 16), (-45, -30, 12)):
        cx, cy = x + dx * s, y + dy * s
        rr = r * s
        p.moveTo(cx, cy - rr).quadTo(cx, cy, cx + rr, cy).quadTo(cx, cy, cx, cy + rr).quadTo(cx, cy, cx - rr, cy)
        p.quadTo(cx, cy, cx, cy - rr)
    return p
