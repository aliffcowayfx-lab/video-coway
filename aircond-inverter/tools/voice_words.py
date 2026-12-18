#!/usr/bin/env python3
"""Turns the whisper transcript of assets/voice/suara.mp3 into captions.json word times,
fixing words whisper misheard (spelling follows SKRIP.md)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
FIX = {"Aircon": "Aircond", "aircon.": "aircond.", "Kompresi": "Kompresor", "Mulu-mula": "Mula-mula",
       "Kitaran": "Kitaran.", "Hasil": "Hasil:", "Kos": "Kos:", "Pilih": "Pilih:"}

words = json.load(open(os.path.join(PROJ, "assets", "voice", "transcript.json")))
out = []
i = 0
while i < len(words):
    w = words[i]
    t, s, e = w["text"], w["start"], w["end"]
    nxt = words[i + 1] if i + 1 < len(words) else None
    if t.lower() == "non" and nxt and nxt["text"].lower().startswith("inverter"):
        t, e = "non-" + nxt["text"], nxt["end"]
        if w["text"][0].isupper():
            t = "Non-" + nxt["text"]
        i += 1
    elif t == "beli" and nxt and nxt["text"] == "yang" and nxt["start"] < 41:
        t = "bil"  # "bil yang bayar balik"
    t = FIX.get(t, t)
    if t == "50%.":
        t = "50%."
    out.append({"w": t, "s": round(s, 3), "e": round(e, 3)})
    i += 1
# a word's caption highlight should not run on through a pause
for a, b in zip(out, out[1:]):
    a["e"] = min(a["e"], b["s"])
    if a["e"] - a["s"] > 0.75:
        a["e"] = round(a["s"] + 0.75, 3)
json.dump({"note": "Word times from the recorded voice (assets/voice/suara.mp3).", "words": out},
          open(os.path.join(PROJ, "captions.json"), "w"), ensure_ascii=False, indent=0)
print(len(out), "words ->", " ".join(x["w"] for x in out))
