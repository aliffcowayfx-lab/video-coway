"""Fill tools/template.html with timings + lip-sync data -> project/index.html."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from timing import OFF, TOTAL, FPS, t, words

ROOT = os.path.dirname(HERE)
PROJ = os.path.join(ROOT, "project")
vis = json.load(open(os.path.join(PROJ, "assets", "visemes.json")))

T = {
    "last": t("LAST"), "call": t("CALL"), "bulan": t("bulan"), "semua": t("Semua"), "coway": t("Coway"),
    "hanya": t("hanya"), "rm20a": t("RM20"), "sebulan": t("sebulan"), "massage": t("Massage"),
    "ya": t("Ya"), "rm20b": t("RM20", 2), "je": t("je"), "tapi": t("Tapi"), "tawaran": t("tawaran"),
    "bulan2": t("bulan", 2), "sahaja": t("sahaja"), "mesej": t("Mesej"), "saya": t("saya"),
    "sekarang": t("sekarang"), "handle": t("@epyxcoway"), "di": t("di"), "sebelum": t("Sebelum"),
    "terlambat": t("terlambat"),
}
# digit onsets from a second Whisper pass that spelled the number out (voice time)
DIGITS = [round(x + OFF, 3) for x in [20.30, 20.68, 20.84, 21.22, 21.62, 21.82, 22.22, 22.74, 23.02, 23.38, 23.68]]
BPM = 128
beats = [round(OFF + i * 60 / BPM, 3) for i in range(int((TOTAL - OFF) * BPM / 60) + 1)
         if not (T["tapi"] - 0.05 <= OFF + i * 60 / BPM < T["mesej"] - 0.05)]

N = "#071a4a"
ICONS = {
 "chair": f'''<svg viewBox="0 0 100 100"><path d="M24 16c6-3 12 1 13 7l6 34h22c5 0 8 3 10 7l9 18h-9l-8-14H38c-5 0-8-3-9-7l-9-35c-1-4 1-8 4-10z" fill="#fff" stroke="{N}" stroke-width="5" stroke-linejoin="round"/><rect x="40" y="44" width="30" height="8" rx="4" fill="#ffd23f" stroke="{N}" stroke-width="4"/><path d="M34 84h44" stroke="{N}" stroke-width="6" stroke-linecap="round"/><circle cx="29" cy="24" r="5" fill="#ff3ea5"/></svg>''',
 "aircon": f'''<svg viewBox="0 0 100 100"><rect x="8" y="20" width="84" height="34" rx="10" fill="#fff" stroke="{N}" stroke-width="5"/><path d="M18 44h64" stroke="{N}" stroke-width="4" stroke-linecap="round"/><circle cx="80" cy="31" r="3.5" fill="#20c95a"/><path d="M28 64c4 6-4 10 0 16M50 64c4 6-4 10 0 16M72 64c4 6-4 10 0 16" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round"/></svg>''',
 "water": f'''<svg viewBox="0 0 100 100"><rect x="26" y="10" width="44" height="80" rx="12" fill="#fff" stroke="{N}" stroke-width="5"/><rect x="34" y="20" width="28" height="14" rx="4" fill="#2ec5ff" stroke="{N}" stroke-width="3"/><path d="M70 44h12v8" fill="none" stroke="{N}" stroke-width="5" stroke-linecap="round"/><path d="M82 60c-4 6-6 9-6 12a6 6 0 0 0 12 0c0-3-2-6-6-12z" fill="#2ec5ff" stroke="{N}" stroke-width="3"/><rect x="36" y="70" width="24" height="10" rx="3" fill="{N}" opacity=".25"/></svg>''',
 "air": f'''<svg viewBox="0 0 100 100"><rect x="28" y="8" width="44" height="84" rx="16" fill="#fff" stroke="{N}" stroke-width="5"/><circle cx="50" cy="44" r="15" fill="none" stroke="{N}" stroke-width="4"/><path d="M50 44c0-8 8-10 10-6M50 44c-8 0-10 8-6 10M50 44c0 8-8 10-10 6M50 44c8 0 10-8 6-10" fill="none" stroke="#20c95a" stroke-width="3.5" stroke-linecap="round"/><path d="M38 74h24M38 81h24" stroke="{N}" stroke-width="4" stroke-linecap="round"/></svg>''',
 "outdoor": f'''<svg viewBox="0 0 100 100"><path d="M18 22h64" stroke="#fff" stroke-width="7" stroke-linecap="round"/><path d="M18 22h64" stroke="{N}" stroke-width="2"/><rect x="12" y="30" width="30" height="58" rx="14" fill="#fff" stroke="{N}" stroke-width="5"/><rect x="58" y="30" width="30" height="58" rx="14" fill="#fff" stroke="{N}" stroke-width="5"/><path d="M27 22v8M73 22v8" stroke="{N}" stroke-width="5"/><rect x="18" y="52" width="18" height="10" rx="3" fill="#2ec5ff"/><rect x="64" y="52" width="18" height="10" rx="3" fill="#2ec5ff"/></svg>''',
 "bed": f'''<svg viewBox="0 0 100 100"><rect x="8" y="22" width="16" height="62" rx="5" fill="#fff" stroke="{N}" stroke-width="5"/><rect x="20" y="50" width="72" height="22" rx="8" fill="#fff" stroke="{N}" stroke-width="5"/><rect x="27" y="38" width="24" height="14" rx="7" fill="#ffd23f" stroke="{N}" stroke-width="4"/><path d="M24 72v12M88 72v12" stroke="{N}" stroke-width="6" stroke-linecap="round"/><path d="M30 61h56" stroke="#ff3ea5" stroke-width="3" stroke-dasharray="6 5"/></svg>''',
 "fridge": f'''<svg viewBox="0 0 100 100"><rect x="24" y="6" width="52" height="88" rx="10" fill="#fff" stroke="{N}" stroke-width="5"/><path d="M24 38h52" stroke="{N}" stroke-width="5"/><path d="M34 18v10M34 50v16" stroke="{N}" stroke-width="5" stroke-linecap="round"/><path d="M58 18l6 6M64 18l-6 6" stroke="#2ec5ff" stroke-width="3" stroke-linecap="round"/></svg>''',
 "washer": f'''<svg viewBox="0 0 100 100"><rect x="14" y="8" width="72" height="84" rx="12" fill="#fff" stroke="{N}" stroke-width="5"/><path d="M14 26h72" stroke="{N}" stroke-width="4"/><circle cx="26" cy="17" r="3.5" fill="#ff3ea5"/><circle cx="37" cy="17" r="3.5" fill="#20c95a"/><rect x="58" y="14" width="20" height="6" rx="3" fill="{N}" opacity=".3"/><circle cx="50" cy="58" r="24" fill="#2ec5ff" stroke="{N}" stroke-width="5"/><path d="M32 62c8-6 14 6 22 0s12-4 14-2" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/></svg>''',
}
PRODUCTS = [
    ("Massage<br>Chair", "chair", "#ff3ea5", t("Massage")),
    ("Aircon", "aircon", "#2ec5ff", t("aircon")),
    ("Penapis<br>Air", "water", "#0a5cff", t("penapis", 1)),
    ("Penapis<br>Udara", "air", "#20c95a", t("penapis", 2)),
    ("Outdoor<br>Filter", "outdoor", "#8a5bff", t("outdoor")),
    ("Set<br>Tilam", "bed", "#ff8a00", t("set")),
    ("Peti<br>Ais", "fridge", "#00b3a4", t("peti")),
    ("Washer<br>Dryer", "washer", "#ff2442", t("washer")),
]
products = [{"label": l, "svg": ICONS[k], "bg": bg, "t": tt} for l, k, bg, tt in PRODUCTS]

# caption phrases (indices into the word list)
W = words()
GROUPS = [(0, 5), (5, 8), (8, 11), (11, 14), (14, 18), (18, 22), (22, 27), (27, 31), (31, 34), (34, 37),
          (37, 40), (40, 42), (42, 44), (44, 46)]
phrases = []
for gi, (a, b) in enumerate(GROUPS):
    ws = []
    for k in range(a, b):
        w, s, e = W[k]
        n = W[k + 1][1] if k + 1 < len(W) else e + 0.3
        if k == b - 1: n = min(n, e + 0.25)
        ws.append({"w": w, "s": s, "n": round(n, 3)})
    end = W[b][1] - 0.02 if b < len(W) else TOTAL - 0.3
    phrases.append({"s": round(W[a][1] - 0.04, 3), "e": round(end, 3), "words": ws})

S = {  # scene windows
    "S1S": 0, "S2S": T["semua"] - 0.2, "S3S": T["massage"] - 0.2, "S4S": T["ya"] - 0.35,
    "S5S": T["tapi"] - 0.2, "S6S": T["mesej"] - 0.2,
}
ends = {"S1": S["S2S"] + 0.25, "S2": S["S3S"] + 0.25, "S3": S["S4S"] + 0.45, "S4": S["S5S"] + 0.25, "S5": S["S6S"] + 0.25, "S6": TOTAL}
data = {"T": T, "total": TOTAL, "fps": FPS, "visemes": vis["visemes"], "level": vis["level"], "beats": beats,
        "digits": DIGITS, "products": products, "phrases": phrases}
html = open(os.path.join(HERE, "template.html")).read()
html = html.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
html = html.replace("__TOTAL__", str(TOTAL))
for k in ("S1", "S2", "S3", "S4", "S5", "S6"):
    st = S[k + "S"]
    html = html.replace(f"__{k}S__", f"{st:.3f}").replace(f"__{k}D__", f"{ends[k] - st:.3f}")
open(os.path.join(PROJ, "index.html"), "w").write(html)
print("wrote project/index.html", {k: round(v, 2) for k, v in T.items()})
