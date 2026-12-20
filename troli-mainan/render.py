#!/usr/bin/env python3
"""Promo edit for the toy shopping-cart set: 18 s, vertical 1080x1920, 30 fps.

    python3 sound.py && python3 render.py      -> output/troli-mainan-promo.mp4

Timeline (seconds):
  0.0 -  2.5  clip 0-2.5 s at normal speed, hook text
  2.5 -  8.0  clip 2.5-6.6 s in smooth slow motion (the toys pouring out)
  8.0 - 11.0  the pile, punch-in then slow zoom
 11.0 - 15.0  product card: red and green carts slide in (panel wipes up over the clip)
 15.0 - 18.0  outro with call to action
All on-screen words are in TEXT below; change them there.
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(os.path.dirname(HERE), "video", "fonts")
SRC = os.path.join(HERE, "assets", "klip-asal.mp4")
OUT = os.path.join(HERE, "output", "troli-mainan-promo.mp4")
W, H, FPS, DUR = 1080, 1920, 30, 18.0
NF = int(DUR * FPS)

TEXT = {
    "hook1": "Anak suka main",
    "hook2": "MASAK-MASAK?",
    "b1": "Tengok ni...",
    "b2": "BANYAK GILA!",
    "b3": "Set Buah & Sayur Mainan",
    "c1": "Warna-warni",
    "c2": "& COMEL!",
    "d1": "LENGKAP DENGAN",
    "d2": "TROLI SHOPPING",
    "red": "MERAH",
    "green": "HIJAU",
    "d3": "Pilih warna kegemaran si kecil!",
    "e1": "HADIAH TERBAIK",
    "e2": "UNTUK SI KECIL",
    "cta": "TEMPAH SEKARANG!",
}

INK = (43, 33, 24)
YELLOW = (255, 210, 63)
PINK = (255, 79, 139)
RED = (230, 48, 58)
GREEN = (22, 163, 136)
WHITE = (255, 255, 255)
ORANGE = (255, 140, 40)

GRADE = "eq=contrast=1.07:brightness=0.015:saturation=1.3:gamma=1.03,unsharp=5:5:0.7:5:5:0"


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"


def emoji(ch, h):
    f = ImageFont.truetype(EMOJI_FONT, 109)
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
    im = im.crop(im.getbbox())
    return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)


# ------------------------------------------------------------------ sprites
def text_sprite(text, fnt, fill, stroke=0, stroke_fill=INK, box=None, pad=(36, 18), radius=28,
                shadow=True, emo=None, tilt=0):
    """Text (optionally on a rounded box, optionally with an emoji after it) as an RGBA image."""
    d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d0.textbbox((0, 0), text, font=fnt, stroke_width=stroke)
    tw, th = r - l, b - t
    e = emoji(emo, int(th * 1.05)) if emo else None
    gap = int(th * 0.25) if e else 0
    cw = tw + (e.width + gap if e else 0)
    px, py = pad if box else (0, 0)
    bw, bh = cw + 2 * px, th + 2 * py
    m = 30
    im = Image.new("RGBA", (bw + 2 * m, bh + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if box:
        d.rounded_rectangle((m, m, m + bw, m + bh), radius, fill=box)
    d.text((m + px - l, m + py - t), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    if e:
        im.alpha_composite(e, (m + px + tw + gap, m + py + (th - e.height) // 2))
    if shadow:
        a = im.getchannel("A").filter(ImageFilter.GaussianBlur(10))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(a.point(lambda v: int(v * 0.45)))
        base = Image.new("RGBA", im.size, (0, 0, 0, 0))
        base.alpha_composite(sh, (0, 0))
        base = base.transform(im.size, Image.AFFINE, (1, 0, 0, 0, 1, -8))
        base.alpha_composite(im)
        im = base
    if tilt:
        im = im.rotate(tilt, Image.BICUBIC, expand=True)
    return im


def card_sprite(path, size=505, tilt=0):
    """Product photo on a white rounded card with a soft shadow."""
    m = 50
    im = Image.new("RGBA", (size + 2 * m, size + 2 * m), (0, 0, 0, 0))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((m, m + 14, m + size, m + size + 14), 44, fill=120)
    sh = Image.new("RGBA", im.size, (90, 40, 20, 0))
    sh.putalpha(mask.filter(ImageFilter.GaussianBlur(18)))
    im.alpha_composite(sh)
    card = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, size - 1, size - 1), 44, fill=WHITE)
    photo = Image.open(path).convert("RGBA").resize((size - 30, size - 30), Image.LANCZOS)
    card.alpha_composite(photo, (15, 15))
    im.alpha_composite(card, (m, m))
    return im.rotate(tilt, Image.BICUBIC, expand=True) if tilt else im


# ------------------------------------------------------------------ easing / animation
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out_back(x):
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def ease_out(x):
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    return 3 * x * x - 2 * x * x * x


def pop(t, t_in, t_out=None, dur=0.32):
    """(scale, alpha) for a sprite that pops in at t_in and shrinks away at t_out."""
    if t < t_in:
        return 0, 0
    x = clamp((t - t_in) / dur)
    s = 0.3 + 0.7 * ease_out_back(x)
    a = clamp((t - t_in) / 0.1)
    if t_out is not None and t > t_out - 0.15:
        y = clamp((t - (t_out - 0.15)) / 0.15)
        s *= 1 - 0.25 * y
        a *= 1 - y
    return s, a


def put(frame, spr, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    if abs(scale - 1) > 0.005:
        spr = spr.resize((max(1, int(spr.width * scale)), max(1, int(spr.height * scale))), Image.BILINEAR)
    if alpha < 0.99:
        spr = spr.copy()
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(spr, (int(cx - spr.width / 2), int(cy - spr.height / 2))) if (
        0 <= int(cx - spr.width / 2) and int(cx + spr.width / 2) <= W and 0 <= int(cy - spr.height / 2)
        and int(cy + spr.height / 2) <= H) else paste_clipped(frame, spr, int(cx - spr.width / 2), int(cy - spr.height / 2))


def paste_clipped(frame, spr, x, y):
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + spr.width), min(H, y + spr.height)
    if x1 <= x0 or y1 <= y0:
        return
    frame.alpha_composite(spr.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


# ------------------------------------------------------------------ video sources
def reader(filtergraph, nframes):
    """Yield graded 1080x1920 RGB frames from the clip through an ffmpeg filtergraph."""
    cmd = ["ffmpeg", "-loglevel", "error", "-i", SRC, "-filter_complex",
           filtergraph + f",scale={W}:-2:flags=lanczos,crop={W}:{H},{GRADE},format=rgb24[out]",
           "-map", "[out]", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    last = None
    for _ in range(nframes):
        buf = p.stdout.read(W * H * 3)
        if len(buf) == W * H * 3:
            last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        yield last
    p.stdout.close()
    p.wait()


def source_ab():
    k = 5.5 / 4.1
    g = (f"[0:v]trim=0:2.5,setpts=PTS-STARTPTS,fps={FPS}[a];"
         f"[0:v]trim=2.5:6.6,setpts=(PTS-STARTPTS)*{k:.5f},"
         f"minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1[b];"
         f"[a][b]concat=n=2:v=1")
    return reader(g, int(8.0 * FPS))


def source_c():
    return reader(f"[0:v]trim=7.6:11.4,setpts=PTS-STARTPTS,fps={FPS}", int(3.4 * FPS))


def vignette():
    y, x = np.mgrid[0:H, 0:W]
    r = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2)
    return (1 - 0.35 * np.clip(r - 0.55, 0, 1) ** 1.4)[..., None].astype(np.float32)


# ------------------------------------------------------------------ product panel background
def panel_bg():
    y = np.linspace(0, 1, H)[:, None, None]
    top, bot = np.array([255, 246, 228]), np.array([255, 222, 214])
    g = (top * (1 - y) + bot * y) * np.ones((1, W, 1))
    # soft glow behind the cards
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx - W / 2) / 520) ** 2 + ((yy - 980) / 520) ** 2))[..., None]
    g = g * (1 - 0.6 * glow) + 255 * 0.6 * glow
    im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")
    # polka dots
    d = ImageDraw.Draw(im)
    for row in range(0, H + 120, 120):
        for col in range(0, W + 120, 120):
            ox = 60 if (row // 120) % 2 else 0
            d.ellipse((col + ox - 9, row - 9, col + ox + 9, row + 9), fill=(255, 190, 170, 255))
    return im


CONFETTI_COLORS = [YELLOW, PINK, RED, GREEN, ORANGE, (90, 170, 255)]


def confetti(rng, n=34):
    return [dict(x=rng.uniform(0, W), y=rng.uniform(0, H), r=rng.uniform(8, 18), vy=rng.uniform(40, 110),
                 vx=rng.uniform(-20, 20), c=CONFETTI_COLORS[i % len(CONFETTI_COLORS)],
                 ph=rng.uniform(0, 6.28), sq=bool(i % 3 == 0)) for i in range(n)]


def draw_confetti(im, parts, t):
    d = ImageDraw.Draw(im)
    for p in parts:
        y = (p["y"] - p["vy"] * t) % (H + 60) - 30
        x = p["x"] + p["vx"] * t + 25 * math.sin(t * 1.7 + p["ph"])
        r = p["r"] * (0.6 + 0.4 * abs(math.sin(t * 3 + p["ph"])))
        if p["sq"]:
            d.rectangle((x - r, y - p["r"] * 0.5, x + r, y + p["r"] * 0.5), fill=p["c"])
        else:
            d.ellipse((x - r, y - r, x + r, y + r), fill=p["c"])


# ------------------------------------------------------------------ main render
def main():
    print("building sprites...")
    anton = lambda s: font("Anton-Regular.ttf", s)
    pblack = lambda s: font("Poppins-Black.ttf", s)
    pxbold = lambda s: font("Poppins-ExtraBold.ttf", s)
    S = {
        "hook1": text_sprite(TEXT["hook1"], pxbold(74), WHITE, stroke=7),
        "hook2": text_sprite(TEXT["hook2"], anton(140), INK, box=YELLOW, tilt=-3),
        "b1": text_sprite(TEXT["b1"], pxbold(74), WHITE, stroke=7),
        "b2": text_sprite(TEXT["b2"], anton(150), WHITE, box=PINK, emo="😍", tilt=2),
        "b3": text_sprite(TEXT["b3"], pblack(58), INK, box=WHITE, pad=(34, 14)),
        "c1": text_sprite(TEXT["c1"], pblack(96), WHITE, stroke=8),
        "c2": text_sprite(TEXT["c2"], anton(150), INK, box=YELLOW, emo="✨", tilt=-2),
        "d1": text_sprite(TEXT["d1"], pblack(64), INK, shadow=False),
        "d2": text_sprite(TEXT["d2"], anton(128), RED, stroke=8, stroke_fill=WHITE, emo="🛒"),
        "red": text_sprite(TEXT["red"], pblack(56), WHITE, box=RED, pad=(40, 10), radius=40),
        "green": text_sprite(TEXT["green"], pblack(56), WHITE, box=GREEN, pad=(40, 10), radius=40),
        "d3": text_sprite(TEXT["d3"], pxbold(52), INK, shadow=False),
        "e1": text_sprite(TEXT["e1"], anton(132), RED, stroke=8, stroke_fill=WHITE),
        "e2": text_sprite(TEXT["e2"], anton(132), GREEN, stroke=8, stroke_fill=WHITE, emo="🎁"),
        "cta": text_sprite(TEXT["cta"], anton(96), WHITE, box=ORANGE, pad=(60, 26), radius=70, emo="🛒"),
        "card_r": card_sprite(os.path.join(HERE, "assets", "troli-merah.jpg"), tilt=4),
        "card_g": card_sprite(os.path.join(HERE, "assets", "troli-hijau.jpg"), tilt=-4),
    }
    finger = emoji("👆", 110)
    bg = panel_bg()
    parts = confetti(np.random.default_rng(3))
    vig = vignette()

    def panel(t):
        """Product panel (t is global time); used from 11.0 s to the end."""
        im = bg.copy()
        draw_confetti(im, parts, t)
        # headline: D until 15.0, then E
        if t < 15.0:
            s, a = pop(t, 11.25, 15.05)
            put(im, S["d1"], W / 2, 300, s, a)
            s, a = pop(t, 11.4, 15.05)
            put(im, S["d2"], W / 2, 430, s, a)
        else:
            s, a = pop(t, 15.05)
            put(im, S["e1"], W / 2, 300, s, a)
            s, a = pop(t, 15.25)
            put(im, S["e2"], W / 2, 460, s, a)
        # cards slide in from the sides, then bob gently
        endy = 1010 if t < 15.0 else 1010 - 60 * ease_in_out(clamp((t - 15.0) / 0.5))
        sc_end = 1.0 if t < 15.0 else 1 - 0.12 * ease_in_out(clamp((t - 15.0) / 0.5))
        for key, side, t_in, lab, lab_t in (("card_r", -1, 11.55, "red", 12.2), ("card_g", 1, 11.85, "green", 12.6)):
            x = clamp((t - t_in) / 0.55)
            if x <= 0:
                continue
            cx = W / 2 + side * 262 * sc_end + side * (1 - ease_out_back(x)) * 700
            cy = endy + 12 * math.sin(t * 2.4 + (0 if side < 0 else 1.6))
            put(im, S[key], cx, cy, sc_end)
            s, a = pop(t, lab_t)
            put(im, S[lab], cx, cy + 320 * sc_end, s * sc_end, a)
        if t < 15.0:
            s, a = pop(t, 13.4, 15.05)
            put(im, S["d3"], W / 2, 1470, s, a)
        else:
            s, a = pop(t, 15.8, dur=0.4)
            pulse = 1 + 0.045 * math.sin(max(0, t - 16.2) * 2 * math.pi * 1.6) if t > 16.2 else 1
            put(im, S["cta"], W / 2, 1420, s * pulse, a)
            if t > 16.3:
                fy = 1590 + 18 * math.sin((t - 16.3) * 2 * math.pi * 1.6)
                put(im, finger, W / 2 + 300, fy, 1, clamp((t - 16.3) / 0.2))
        return im

    print("rendering frames...")
    enc = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", os.path.join(HERE, "output", "_mix.wav"),
         "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", "-shortest", OUT], stdin=subprocess.PIPE)
    ab, c = source_ab(), source_c()
    for f in range(NF):
        t = f / FPS
        if t < 8.0:
            arr = next(ab)
        elif t < 11.4:
            arr = next(c)
            # punch-in at the cut, then a slow push
            z = 1.22 - 0.14 * ease_out(clamp((t - 8.0) / 0.35)) + 0.06 * clamp((t - 8.35) / 3.0)
            cw, ch = int(W / z), int(H / z)
            x0, y0 = (W - cw) // 2, int((H - ch) * 0.45)
            arr = np.asarray(Image.fromarray(arr[y0:y0 + ch, x0:x0 + cw]).resize((W, H), Image.BICUBIC))
        else:
            arr = None
        if arr is not None:
            arr = (arr.astype(np.float32) * vig).astype(np.uint8)
            fr = Image.fromarray(arr).convert("RGBA")
            # captions over the clip
            s, a = pop(t, 0.25, 2.55)
            put(fr, S["hook1"], W / 2, 330, s, a)
            s, a = pop(t, 0.85, 2.55)
            put(fr, S["hook2"], W / 2, 480, s, a)
            s, a = pop(t, 3.0, 7.9)
            put(fr, S["b1"], W / 2, 330, s, a)
            s, a = pop(t, 3.6, 7.9)
            put(fr, S["b2"], W / 2, 490, s, a)
            s, a = pop(t, 5.5, 7.9)
            put(fr, S["b3"], W / 2, 1400, s, a)
            s, a = pop(t, 8.15, 11.3)
            put(fr, S["c1"], W / 2, 340, s, a)
            s, a = pop(t, 8.9, 11.3)
            put(fr, S["c2"], W / 2, 510, s, a)
            # white flash on the B->C cut
            fl = clamp(1 - abs(t - 8.0) / 0.12) * 0.85
            if fl > 0:
                fr = Image.blend(fr, Image.new("RGBA", (W, H), (255, 255, 255, 255)), fl)
        else:
            fr = None
        if t >= 11.0:
            p = panel(t)
            if t < 11.4 and fr is not None:
                y = int(H * (1 - ease_out(clamp((t - 11.0) / 0.4))))
                # rounded top edge on the sliding panel
                mask = Image.new("L", (W, H), 0)
                ImageDraw.Draw(mask).rounded_rectangle((0, 0, W, H + 80), 70, fill=255)
                p.putalpha(mask)
                paste_clipped(fr, p, 0, y)
            else:
                fr = p
        enc.stdin.write(fr.convert("RGB").tobytes())
        if f % 60 == 0:
            print(f"  {t:4.1f}s")
    enc.stdin.close()
    enc.wait()
    print("wrote", OUT)


if __name__ == "__main__":
    sys.exit(main())
