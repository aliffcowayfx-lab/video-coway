"""Shared timeline (seconds), taken from the voiceover's word timings (captions.json).
render.py draws on these moments and sound.py puts sound effects on the same ones."""

DUR = 84.6  # voice ends at 83.2; the last card holds a little longer

# scene start times (a whoosh + wipe on each)
SCENE_T = [0.0, 3.2, 6.6, 9.9, 14.05, 18.45, 23.9, 27.62, 29.78, 31.92, 33.94, 35.92, 38.14, 39.94,
           42.1, 43.64, 45.9, 56.7, 64.14, 70.28, 73.68, 76.7]

# product parade: (scene start, label, product, name word, "RM18" word, ray colour, base colour)
PARADE = [
    (27.62, "PENAPIS AIR", "penapis-air", 27.72, 28.72, "#18E0FF", "#0A9EE0"),
    (29.78, "PENAPIS UDARA", "penapis-udara", 29.86, 30.84, "#C8FF2E", "#86D600"),
    (31.92, "WASHER DRYER", "washer-dryer", 32.00, 32.64, "#FF5FDC", "#C81AAE"),
    (33.94, "PETI AIS", "peti-ais", 34.02, 34.64, "#FFE94A", "#FFB800"),
    (35.92, "OUTDOOR FILTER", "outdoor-filter", 36.00, 36.66, "#A46BFF", "#6A1BFF"),
    (38.14, "SET TILAM", "set-tilam", 38.24, 38.84, "#FF9A3C", "#FF5A1A"),
    (39.94, "MASSAGE CHAIR", "massage-chair", 40.02, 40.84, "#45F0D0", "#0FB59A"),
    (42.10, "AIRCOND", "aircond", 42.18, 42.64, "#FF7AA8", "#F0306E"),
]

# big hits: shake + white flash + boom
BIG = [14.14, 19.52, 24.78, 44.46, 71.22, 74.88, 75.78]
# smaller hits: stamps, labels landing
HIT = ([0.56, 4.26, 7.58, 8.58, 11.86, 15.04, 19.16, 26.1, 26.56] + [p[4] for p in PARADE]
       + [64.54, 65.96, 67.08, 68.16, 69.24, 72.1, 72.98, 73.76, 74.22, 74.52, 76.78])
# pops: bubbles, tags, small things appearing
POP = ([1.38, 3.3, 5.94, 6.7, 9.96, 12.46, 15.88, 17.32, 17.5, 17.68, 18.54, 20.14, 22.84, 23.98]
       + [p[3] for p in PARADE] + [43.64 + i * 0.09 for i in range(8)]
       + [45.98, 48.18, 50.04, 51.58, 52.56, 54.24, 55.46, 56.78, 58.16, 60.3, 62.66, 65.38, 66.54, 67.56]
       + [70.36, 76.9 + 0.1 * 0, 77.6, 78.68, 79.68, 82.26] + [76.9 + i * 0.09 for i in range(8)])
COIN = [24.78, 44.46] + [p[4] for p in PARADE]   # cha-ching on every RM18
SCRATCH = 14.14                                   # record scratch on "Eh"
BUZZ = [(4.94, 1.6)]                              # noisy fridge (start, length)
DRIPS = [1.5 + 0.62 * i for i in range(3)] + [7.7 + 0.42 * i for i in range(5)]
CHIME = [15.88, 17.32, 22.84, 45.98, 59.7, 62.66, 82.26]
RISERS = [(16.4, 2.1), (73.0, 1.85)]               # (start, length) builds before drops
ALARM = (70.3, 3.35)
