"""Shared timing for render.py and sound.py. Everything sits on a 125 BPM beat grid."""
BPM = 125
BEAT = 60 / BPM            # 0.48 s
BAR = 4 * BEAT             # 1.92 s
FPS = 30
W, H = 1080, 1920


def b(n):
    """time of beat n"""
    return round(n * BEAT, 4)


# scene: (name, start, end)
SCENES = [
    ("hook", b(0), b(8)),          # 0.00 - 3.84   "AIR PAIP LEMAH?"  "MANDI TAK PUAS?"
    ("reveal", b(8), b(16)),       # 3.84 - 7.68   "MASALAH SELESAI!" + pump
    ("footage", b(16), b(40)),     # 7.68 - 19.20  real installation video
    ("features", b(40), b(60)),    # 19.20 - 28.80 4 features x 5 beats
    ("models", b(60), b(76)),      # 28.80 - 36.48 3 models
    ("box", b(76), b(84)),         # 36.48 - 40.32 what's in the box
    ("cta", b(84), b(96)),         # 40.32 - 46.08 order now
]
DUR = SCENES[-1][2]

# footage clips: (source start s, length in beats, caption line 1, caption line 2)
CLIPS = [
    (0.55, 6, "MUDAH DIPASANG", "CUCUK PLUG & TERUS GUNA"),
    (7.00, 8, "MOD AUTO", "AIR MENGALIR, PAM HIDUP SENDIRI"),
    (15.75, 5, "ADA MOD MANUAL", "BOLEH TUKAR AUTO / MANUAL"),
    (22.20, 5, "TUTUP PAIP", "PAM AUTO BERHENTI"),
]
CLIP_T = []  # (video start, video end, src start)
_t = b(16)
for src, beats, *_ in CLIPS:
    CLIP_T.append((_t, round(_t + beats * BEAT, 4), src))
    _t = round(_t + beats * BEAT, 4)

FEATURE_T = [b(40 + 5 * i) for i in range(4)]
MODEL_T = [b(62), b(63.5), b(65)]
BOX_T = [b(77.5), b(78.5), b(79.5)]

# moments that get a hard hit (camera shake + impact sound)
HITS = [b(0), b(1), b(4), b(5), b(8), b(16), b(84), b(88)]
# quick whooshes (transitions)
WHOOSHES = [b(7.6), b(15.6)] + [t - 0.12 for t, _, _ in CLIP_T[1:]] + [t - 0.12 for t in FEATURE_T] + \
    [b(59.6), b(75.6), b(83.6)]
POPS = MODEL_T + BOX_T + [b(10), b(12), b(86), b(90)]
