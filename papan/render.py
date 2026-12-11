#!/usr/bin/env python3
"""Render the whiteboard video (1080x1920, 30 fps) from timeline.py.

    python3 papan/render.py                      # full render -> output/_video_only.mp4
    python3 papan/render.py --still 28.9 a.png   # one frame, for checking
    python3 papan/render.py --sheet 0 20 sheet.jpg   # contact sheet of frames, one per second
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
import skia
from PIL import Image as PILImage, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import timeline as TL  # noqa: E402
from engine import BOARD_H, BOARD_W, GAPX, GAPY, PH, PW, SCREEN_TOP, star  # noqa: E402
from gfx import (NAVY, P, WHITE, clamp, col, draw_hand, eio, eo, eob, font, hx, mix, prog, rrect,  # noqa: E402
                 text, tw)

W, H, FPS = 1080, 1920, 30
DUR = TL.DUR
NFRAMES = int(round(DUR * FPS))
CX = W / 2
VIEW_CY = SCREEN_TOP + PH / 2        # screen y of a page's centre when the camera is on it
PAGES = TL.PAGES
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


# ------------------------------------------------------------------ background (world space)
MARGIN = 2600
BG_SCALE = 10


def _make_bg():
    """Each page's tint, blended into its neighbours, as one soft image over the whole board."""
    w = (BOARD_W + 2 * MARGIN) // BG_SCALE
    h = (BOARD_H + 2 * MARGIN) // BG_SCALE
    acc = np.zeros((h, w, 3), np.float64)
    wsum = np.zeros((h, w, 1), np.float64)
    yy, xx = np.mgrid[0:h, 0:w]
    for pg in PAGES:
        cx = (pg.ox + PW / 2 + MARGIN) / BG_SCALE
        cy = (pg.oy + PH / 2 + MARGIN) / BG_SCALE
        d2 = ((xx - cx) / (PW * 0.75 / BG_SCALE)) ** 2 + ((yy - cy) / (PH * 0.75 / BG_SCALE)) ** 2
        wt = np.exp(-d2 * 1.3)[..., None] + 1e-6
        acc += np.array(hx(pg.tint), np.float64) * wt
        wsum += wt
    img = acc / wsum
    # light diagonal sheen + subtle noise so big flat areas never band
    sheen = (np.sin((xx * 0.7 + yy) / 90.0) * 0.5 + 0.5)[..., None]
    img = img * (0.97 + 0.05 * sheen)
    img = np.clip(img, 0, 255).astype(np.uint8)
    pil = PILImage.fromarray(img).filter(ImageFilter.GaussianBlur(6))
    arr = np.ascontiguousarray(np.dstack([np.asarray(pil), np.full((h, w), 255, np.uint8)]))
    return skia.Image.fromarray(arr, colorType=skia.kRGBA_8888_ColorType)


BG = _make_bg()


def _dot_tile():
    s = 46
    surf = skia.Surface(s, s)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    c.drawCircle(s / 2, s / 2, 2.4, P("#2B2350", 0.16))
    return surf.makeImageSnapshot()


DOTS = _dot_tile().makeShader(skia.TileMode.kRepeat, skia.TileMode.kRepeat, SAMP)

# floating doodles around the pages (world space), deterministic
_rng = np.random.default_rng(11)
DECOR = []
for pg in PAGES:
    for _ in range(9):
        side = _rng.integers(0, 4)
        if side == 0:
            x, y = pg.ox - GAPX * _rng.uniform(0.1, 0.9), pg.oy + _rng.uniform(0, PH)
        elif side == 1:
            x, y = pg.ox + PW + GAPX * _rng.uniform(0.1, 0.9), pg.oy + _rng.uniform(0, PH)
        elif side == 2:
            x, y = pg.ox + _rng.uniform(0, PW), pg.oy + PH + GAPY * _rng.uniform(0.15, 0.85)
        else:
            x, y = pg.ox + _rng.uniform(0, PW), pg.oy - GAPY * _rng.uniform(0.15, 0.85)
        DECOR.append((x, y, _rng.integers(0, 4), _rng.uniform(18, 46), _rng.uniform(0, 6.28),
                      mix(pg.tint, "#3A2A6A", 0.42)))


def draw_decor(c, t):
    for x, y, kind, r, ph, colr in DECOR:
        bob = math.sin(t * 1.3 + ph) * 8
        a = 0.55
        if kind == 0:
            star(c, x, y + bob, r, colr, a, rot=t * 20 + ph * 50)
        elif kind == 1:
            c.drawCircle(x, y + bob, r * 0.6, P(colr, a, stroke=5))
        elif kind == 2:
            c.drawPath(skia.Path().moveTo(x - r, y + bob).lineTo(x + r, y + bob)
                       .moveTo(x, y + bob - r).lineTo(x, y + bob + r), P(colr, a, stroke=6))
        else:
            p = skia.Path()
            for i in range(20):
                xx = x - r * 1.5 + i * r * 0.15
                yy = y + bob + math.sin(i * 0.9 + ph) * r * 0.3
                p.moveTo(xx, yy) if i == 0 else p.lineTo(xx, yy)
            c.drawPath(p, P(colr, a, stroke=5))


# ------------------------------------------------------------------ camera
def page_center(pg):
    return pg.ox + PW / 2, pg.oy + PH / 2


OV_Z = min(W / BOARD_W, (H - 300) / BOARD_H) * 0.97
OV_SCREEN_Y = 835   # screen y of the board centre in the overview
OV_C = (BOARD_W / 2, BOARD_H / 2)


def camera(t):
    """World point shown at screen (CX, VIEW_CY), and zoom."""
    cur = PAGES[0]
    for pg in PAGES:
        if t >= pg.t_in - pg.move:
            cur = pg
    i = cur.idx
    cx, cy = page_center(cur)
    z = 1.0
    if i > 0 and t < cur.t_in:
        k = eio(prog(t, cur.t_in - cur.move, cur.move))
        px, py = page_center(PAGES[i - 1])
        cx, cy = px + (cx - px) * k, py + (cy - py) * k
        z = 1.0 - 0.16 * math.sin(math.pi * k)
    else:
        # slow push-in while a page is being written
        t0 = cur.t_in
        z = 1.0 + 0.025 * eo(prog(t, t0, 6.0))
    # intro: start slightly zoomed in
    z *= 1.0 + 0.06 * (1 - eo(prog(t, 0, 0.9)))
    if t >= TL.OVERVIEW_T:
        k = eio(prog(t, TL.OVERVIEW_T, 1.5))
        ocy = OV_C[1] - (OV_SCREEN_Y - VIEW_CY) / OV_Z   # world y that lands on VIEW_CY
        cx, cy = cx + (OV_C[0] - cx) * k, cy + (ocy - cy) * k
        z = math.exp(math.log(z) + (math.log(OV_Z) - math.log(z)) * k)
        z *= 1 + 0.03 * prog(t, TL.OVERVIEW_T + 1.5, 3.0)
    return cx, cy, z


def w2s(x, y, cam):
    cx, cy, z = cam
    return CX + (x - cx) * z, VIEW_CY + (y - cy) * z


# ------------------------------------------------------------------ the hand
PENS = sorted((e for pg in PAGES for e in pg.els if e.pen), key=lambda e: e.t0)
REST = (1260, 2250)


def pen_world(e, f):
    x, y = e.pen_at(f)
    return x + e.page.ox, y + e.page.oy


def hand_state(t, cam):
    """Screen position of the pen tip, lift (0 touching .. 1 raised), ink colour, visible."""
    if t >= TL.OVERVIEW_T:
        last = PENS[-1]
        a = w2s(*pen_world(last, 1), cam)
        k = eio(prog(t, TL.OVERVIEW_T, 0.6))
        return (a[0] + (REST[0] - a[0]) * k, a[1] + (REST[1] - a[1]) * k), k, last.colr
    prev = nxt = None
    for e in PENS:
        if e.t0 <= t < e.t1:
            x, y = w2s(*pen_world(e, e.f(t)), cam)
            return (x, y), 0.0, e.colr
        if e.t1 <= t:
            prev = e
        elif nxt is None:
            nxt = e
    if prev is None:
        b = w2s(*pen_world(nxt, 0), cam)
        k = eio(prog(t, nxt.t0 - 0.6, 0.6))
        return (REST[0] + (b[0] - REST[0]) * k, REST[1] + (b[1] - REST[1]) * k), 1 - k, nxt.colr
    a = w2s(*pen_world(prev, 1), cam)
    if nxt is None:
        return a, 0.3, prev.colr
    b = w2s(*pen_world(nxt, 0), cam)
    gap = nxt.t0 - prev.t1
    if gap <= 1.7:
        d = min(gap, 0.55)
        k = eio(prog(t, nxt.t0 - d, d))
        lift = math.sin(math.pi * k) * min(1, gap / 0.4)
        # small settle after finishing a stroke
        lift = max(lift, 0.35 * math.sin(math.pi * prog(t, prev.t1, 0.25)))
        return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k), lift, nxt.colr if k > 0.5 else prev.colr
    # long pause: pull the hand back towards the corner, then return
    k_out = eio(prog(t, prev.t1 + 0.1, 0.55))
    k_in = eio(prog(t, nxt.t0 - 0.6, 0.6))
    mid = (a[0] * 0.25 + REST[0] * 0.75, a[1] * 0.25 + REST[1] * 0.75)
    if k_in <= 0:
        return (a[0] + (mid[0] - a[0]) * k_out, a[1] + (mid[1] - a[1]) * k_out), k_out, prev.colr
    return (mid[0] + (b[0] - mid[0]) * k_in, mid[1] + (b[1] - mid[1]) * k_in), 1 - k_in, nxt.colr


# ------------------------------------------------------------------ captions (karaoke pill)
WORDS = TL.WORDS


def build_chunks(words):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["w"] for x in cur)
        brk = (nxt is None or w.get("br") or len(cur) >= 4 or w["w"][-1] in ".,?" or nxt["s"] - w["e"] > 0.35
               or len(txt) + len(nxt["w"]) > 22)
        if brk:
            chunks.append(cur)
            cur = []
    out = []
    for i, ch in enumerate(chunks):
        s = ch[0]["s"] - 0.08
        e = ch[-1]["e"] + 0.4
        if i + 1 < len(chunks):
            e = min(e, chunks[i + 1][0]["s"] - 0.08)
            e = max(e, ch[-1]["e"])
        out.append((s, e, ch))
    return out


CHUNKS = build_chunks(WORDS)
CAP_Y = 1590
CAP_SIZE = 50


def draw_captions(c, t):
    if t >= TL.VOICE_END + 0.2:
        return
    for s, e, ch in CHUNKS:
        if not (s <= t < e):
            continue
        f = font("xb", CAP_SIZE)
        gap = 15
        words = [w["w"] for w in ch]
        widths = [f.measureText(x) for x in words]
        total = sum(widths) + gap * (len(ch) - 1)
        k = min(1.0, 900 / total)
        a_in = eo(prog(t, s, 0.14))
        a_out = 1 - prog(t, e - 0.1, 0.1)
        alpha = a_in * a_out
        sc = k * (0.92 + 0.08 * eob(prog(t, s, 0.3)))
        c.save()
        c.translate(CX, CAP_Y + (1 - a_in) * 18)
        c.scale(sc, sc)
        pw, ph = total + 64, CAP_SIZE * 1.75
        rrect(c, -pw / 2, -ph / 2 + 8, pw, ph, ph / 2, P("#2A1B4A", 0.22 * alpha, blur=14))
        rrect(c, -pw / 2, -ph / 2, pw, ph, ph / 2, P(WHITE, 0.96 * alpha))
        x = -total / 2
        for w, wd in zip(ch, widths):
            active = w["s"] - 0.04 <= t < w["e"] + 0.03
            spoken = t >= w["s"] - 0.04
            if active:
                q = eob(prog(t, w["s"] - 0.04, 0.16))
                rrect(c, x - 9, -CAP_SIZE * 0.62, (wd + 18) * min(1, q), CAP_SIZE * 1.24, 14,
                      P("#FFD84D", alpha))
            colr = NAVY if spoken else "#9AA0B8"
            text(c, w["w"], x + wd / 2, 0, CAP_SIZE, colr, "xb", alpha=alpha)
            x += wd + gap
        c.restore()


# ------------------------------------------------------------------ end card pill (during overview)
def draw_endcard(c, t):
    if t < TL.OVERVIEW_T + 0.9:
        return
    q = prog(t, TL.OVERVIEW_T + 0.9, 0.45)
    s = eob(q)
    a = clamp(q * 2)
    c.save()
    c.translate(CX, 1770)
    c.scale(s, s)
    label = "DM  FX Coway  sekarang!"
    f = font("black", 52)
    w = f.measureText(label) + 140
    rrect(c, -w / 2, -52 + 10, w, 104, 52, P("#2A1B4A", 0.3 * a, blur=16))
    rrect(c, -w / 2, -52, w, 104, 52, P("#E0313C", a))
    # chat icon
    ic = skia.Path()
    ic.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2 + 34, -24, 54, 40), 12, 12))
    ic.moveTo(-w / 2 + 46, 16).lineTo(-w / 2 + 44, 30).lineTo(-w / 2 + 60, 16)
    c.drawPath(ic, P(WHITE, a))
    text(c, label, 36, 2, 52, WHITE, "black", alpha=a)
    c.restore()


# ------------------------------------------------------------------ frame
def draw_world(c, t, cam):
    cx, cy, z = cam
    c.save()
    c.translate(CX, VIEW_CY)
    c.scale(z, z)
    c.translate(-cx, -cy)
    # tinted board
    c.drawImageRect(BG, skia.Rect.MakeXYWH(-MARGIN, -MARGIN, BOARD_W + 2 * MARGIN, BOARD_H + 2 * MARGIN), SAMP)
    dp = skia.Paint(AntiAlias=True)
    dp.setShader(DOTS)
    # dot grid fades out when zoomed far out (it would just look like noise)
    dp.setAlphaf(clamp((z - 0.3) / 0.4))
    if z > 0.3:
        hw, hh = W / 2 / z + 50, H / z + 50
        c.drawRect(skia.Rect.MakeLTRB(cx - hw, cy - hh, cx + hw, cy + hh), dp)
    draw_decor(c, t)
    # pages in view
    vx0, vx1 = cx - CX / z - 50, cx + CX / z + 50
    vy0, vy1 = cy - VIEW_CY / z - 50, cy + (H - VIEW_CY) / z + 50
    for pg in PAGES:
        if pg.ox > vx1 or pg.ox + PW < vx0 or pg.oy > vy1 or pg.oy + PH + 200 < vy0:
            continue
        pg.draw(c, t)
    c.restore()


def draw_overlay(c, t):
    # soft vignette
    vp = skia.Paint()
    vp.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, H * 0.45), H * 0.8,
                                                [col("#000000", 0), col("#000000", 0), col("#2A1B4A", 0.18)],
                                                [0, 0.6, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), vp)
    # fade from / to white at the very start and end
    a = 1 - prog(t, 0, 0.35)
    if a > 0:
        c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, a))
    e = prog(t, DUR - 0.5, 0.5)
    if e > 0:
        c.drawRect(skia.Rect.MakeWH(W, H), P(WHITE, e))


def draw_frame(c, frame):
    t = frame / FPS
    cam = camera(t)
    draw_world(c, t, cam)
    (hx_, hy_), lift, ink = hand_state(t, cam)
    z = cam[2]
    if hy_ < H + 200:
        draw_hand(c, hx_, hy_, ink, scale=0.56 * (0.55 + 0.45 * min(1, z)), lift=lift)
    draw_captions(c, t)
    draw_endcard(c, t)
    draw_overlay(c, t)


def new_surface():
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    return buf, surf


def render_range(args):
    start, end, path = args
    buf, surf = new_surface()
    c = surf.getCanvas()
    ff = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in range(start, end):
        c.clear(skia.ColorWHITE)
        draw_frame(c, f)
        surf.flushAndSubmit()
        ff.stdin.write(buf.tobytes())
    ff.stdin.close()
    ff.wait()
    return path


def still(t):
    buf, surf = new_surface()
    c = surf.getCanvas()
    c.clear(skia.ColorWHITE)
    draw_frame(c, int(round(t * FPS)))
    surf.flushAndSubmit()
    return PILImage.fromarray(buf[..., :3].copy())


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        still(float(sys.argv[2])).save(sys.argv[3])
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--sheet":
        t0, t1, path = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        step = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
        ts = list(np.arange(t0, t1, step))
        tw_, th_ = 270, 480
        cols = 8
        sheet = PILImage.new("RGB", (tw_ * cols, th_ * math.ceil(len(ts) / cols)), "white")
        from PIL import ImageDraw
        d = ImageDraw.Draw(sheet)
        for i, t in enumerate(ts):
            im = still(t).resize((tw_, th_))
            sheet.paste(im, ((i % cols) * tw_, (i // cols) * th_))
            d.text(((i % cols) * tw_ + 4, (i // cols) * th_ + 4), f"{t:.1f}", fill=(255, 0, 0))
        sheet.save(path, quality=85)
        return
    out_dir = os.path.join(REPO, "output")
    tmp = os.path.join(out_dir, "_parts_papan")
    os.makedirs(tmp, exist_ok=True)
    n = os.cpu_count() or 4
    per = math.ceil(NFRAMES / (n * 4))
    jobs = [(s, min(NFRAMES, s + per), os.path.join(tmp, f"p{i:03d}.mp4"))
            for i, s in enumerate(range(0, NFRAMES, per))]
    with Pool(n) as pool:
        for i, _ in enumerate(pool.imap(render_range, jobs)):
            print(f"  part {i + 1}/{len(jobs)} done", flush=True)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as fh:
        fh.writelines(f"file '{j[2]}'\n" for j in jobs)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    os.path.join(out_dir, "_video_only.mp4")], check=True)
    for j in jobs:
        os.remove(j[2])
    os.remove(lst)
    os.rmdir(tmp)
    print("video ->", os.path.join(out_dir, "_video_only.mp4"))


if __name__ == "__main__":
    main()
