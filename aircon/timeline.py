"""Shared timing for the aircon video: render.py (picture) and sound.py (music + SFX) both read
this, so camera punches, flashes, kicks and sound hits land on the same frames as the voice.
All times are seconds into aircon/assets/voiceover.mp3.
"""
DUR = 63.0
STEP = 0.5  # one beat at 120 BPM


def grid(t0, t1, step=STEP, off=0.0):
    out, k = [], 0
    while t0 + off + k * step < t1 - 1e-6:
        out.append(round(t0 + off + k * step, 4))
        k += 1
    return out


def roll(t0, t1):
    """Snare roll that speeds up: quarter notes -> eighths -> sixteenths -> 32nds."""
    out, t, n = [], t0, t1 - t0
    while t < t1 - 0.03:
        out.append(round(t, 4))
        f = (t - t0) / n
        t += 0.25 if f < 0.35 else 0.125 if f < 0.7 else 0.0625 if f < 0.9 else 0.03125
    return out


# ---------------------------------------------------------------- music sections
HOOK_HITS = [0.0, 0.74, 1.72, 2.94]          # "Bil elektrik NAIK, TAPI ... TIDUR"
GROOVE = [(5.2, 21.0), (23.56, 26.2), (27.4, 31.8)]  # tense minor groove, four-on-the-floor
THINK = (21.0, 23.56)                         # "Nak pasang aircon?" - hats + pad only
STOP = 26.2                                   # "terus BATAL niat" - everything cuts out
BUILD = (31.8, 34.98)                         # snare roll + riser into the reveal
DROP = (35.32, 48.4)                          # "aircon COWAY" - bright major drop
BREAK = (48.4, 58.34)                         # "Bayangkan malam ni" - dreamy, soft
FINAL_BUILD = (58.34, 61.0)
FINAL_HIT = 61.04                             # "KEPERLUAN."

KICKS = list(HOOK_HITS)
CLAPS, HATS = [], []
for a, b in GROOVE:
    KICKS += grid(a, b)
    HATS += grid(a, b, off=0.25)
    if a >= 11.0 or b > 11.1:
        CLAPS += [x for x in grid(a, b, 1.0, 0.5) if x >= 11.1]
HATS += grid(*THINK, step=0.25)
KICKS += grid(*DROP)
CLAPS += grid(*DROP, step=1.0, off=0.5)
HATS += grid(*DROP, step=0.25, off=0.125)
KICKS += grid(52.24, 58.3, 1.0)               # soft heartbeat-kick returns at "bangun segar"
ROLLS = roll(*BUILD) + roll(*FINAL_BUILD)
KICKS = sorted(set(KICKS))

# ---------------------------------------------------------------- hits (picture + sound)
# (time, strength): camera shake + impact sound
IMPACTS = [(0.0, 0.7), (0.74, 1.0), (2.94, 0.9), (4.32, 0.9), (5.5, 0.6), (7.86, 0.8), (10.26, 1.0),
           (12.88, 0.5), (14.94, 0.8), (19.58, 0.6), (24.72, 0.8), (26.2, 1.0), (32.86, 0.9),
           (35.32, 1.2), (35.8, 0.8), (36.66, 0.8), (40.1, 0.6), (43.2, 0.5), (44.86, 1.1),
           (52.9, 0.5), (54.56, 0.5), (57.8, 0.7), (61.04, 1.2)]
FLASHES = [0.0, 0.74, 2.94, 4.32, 10.26, 14.94, 26.2, 32.86, 35.32, 36.66, 44.86, 61.04]

# scene table: (start, end, name) - render.py maps names to drawing functions
SCENES = [
    (0.0, 1.66, "bill"), (1.66, 3.66, "tidur"), (3.66, 5.15, "apa"), (5.15, 6.75, "jam"),
    (6.75, 11.1, "kipas"), (11.1, 14.25, "peluh"), (14.25, 16.7, "terjaga"), (16.7, 20.9, "makayah"),
    (20.9, 23.5, "fikir"), (23.5, 27.25, "batal"), (27.25, 31.6, "pelanggan"), (31.6, 33.95, "melambung"),
    (33.95, 35.32, "sebab"), (35.32, 36.6, "reveal"), (36.6, 38.85, "inverter"), (38.85, 40.5, "onoff"),
    (40.5, 44.2, "bintang"), (44.2, 46.45, "harga"), (46.45, 48.4, "servis"), (48.4, 52.1, "malam"),
    (52.1, 53.6, "segar"), (53.6, 55.65, "rumah"), (55.65, 58.3, "lari"), (58.3, DUR + 1, "final"),
]
WHOOSH = [s - 0.18 for s, _, n in SCENES[1:] if n not in ("reveal",)]

# small UI sounds, matched to the moment a word/graphic pops on screen
POPS = [0.0, 1.84, 2.58, 3.66, 4.16, 5.2, 5.78, 7.12, 7.58, 9.74, 11.22, 11.62, 12.66, 13.64, 14.32,
        15.78, 16.82, 17.82, 18.5, 21.0, 21.38, 22.1, 24.4, 25.94, 27.4, 28.34, 29.52, 30.68, 32.28,
        33.98, 34.4, 34.74, 37.5, 38.08, 38.94, 39.38, 39.8, 40.6, 41.84, 44.3, 45.9, 46.56, 46.98, 47.4,
        48.6, 49.98, 50.56, 52.24, 53.7, 55.74, 57.18, 57.5, 58.34, 59.4, 60.88, 61.9]
POPS += [27.72 + 0.1 * i for i in range(5)] + [28.34 + 0.12 * i for i in range(5)]
STARS = [41.14 + 0.14 * i for i in range(5)]  # "5 BINTANG" - one chime per star
TOGGLES = [39.62, 39.8, 39.95, 40.1, 40.25]   # on/off switch flips
CLOCK_FLIPS = [5.2, 5.32, 5.42]
ALARM = (19.58, 20.9)
FAN = (6.84, 11.1)
