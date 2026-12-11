#!/usr/bin/env python3
"""Turn the Whisper word timings (whisper_raw.json) into clean caption words (captions.json):
fix mis-heard words, join split tokens ("RM3" + ",000"), drop a hallucinated phrase, and pull
late/early word starts onto the real speech onset found in the voice's loudness."""
import json
import os
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
VOICE = os.path.join(REPO, "assets", "papan", "voiceover.mp3")

FIX = {"ribat": "rebat", "Keuangan": "Kewangan", "Epix": "FX", "Massage": "Massage", "-Trade": "-Trade"}


def main():
    raw = json.load(open(os.path.join(HERE, "whisper_raw.json")))
    words = []
    for seg in raw:
        for w in seg["words"]:
            words.append({"w": w["w"].strip(), "s": round(w["s"], 2), "e": round(w["e"], 2),
                          "first": w is seg["words"][0], "br": w is seg["words"][-1]})
    # hallucinated repeat around 86 s: whisper wrote "Buka kerusi, bawa ke rumah, dan bawa ke rumah"
    words = [w for w in words if not (85.9 <= w["s"] <= 86.67)]
    for w in words:
        if w["w"] == "Buka" and 86.6 < w["s"] < 86.7:
            w["s"], w["e"] = 86.06, 86.64
        if w["w"] == "kulit,":
            w["s"] = 86.64
    # join tokens that whisper split ("RM3" ",000", "Kira" "-kira", "X" "-Trade")
    out = []
    for w in words:
        if out and (w["w"].startswith(",") or w["w"].startswith("-")):
            out[-1]["w"] += w["w"]
            out[-1]["e"] = w["e"]
            out[-1]["br"] = w["br"]
        else:
            out.append(dict(w))
    for w in out:
        core = w["w"].rstrip(".,?")
        tail = w["w"][len(core):]
        if core in FIX:
            w["w"] = FIX[core] + tail
    # loudness envelope (10 ms hops) to correct word starts that whisper stretched over a pause
    a = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", VOICE, "-ac", "1", "-ar", "16000",
                                      "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
    hop = 160
    rms = np.sqrt(np.mean(a[: len(a) // hop * hop].reshape(-1, hop) ** 2, 1))
    thr = np.percentile(rms, 60) * 0.35
    loud = rms > thr
    for i, w in enumerate(out):
        dur = w["e"] - w["s"]
        n = len(w["w"].strip(".,?"))
        plaus = 0.09 * n + 0.12
        if w.get("first") and not any(ch.isdigit() for ch in w["w"]) and dur > plaus + 0.18:
            i0, i1 = int(w["s"] * 100), int((w["e"] - 0.08) * 100)
            # last silent->loud transition inside the word window = the real onset
            on = None
            for k in range(i1, i0, -1):
                if loud[k] and not loud[k - 1] and all(not loud[j] for j in range(max(i0, k - 14), k)):
                    on = k
                    break
            if on is not None:
                w["s"] = round(max(w["s"], min(on / 100, w["e"] - 0.12)), 2)
    # starts checked by re-transcribing the clip on its own
    for w in out:
        if w["w"] == "Berminat?":
            w["s"] = 120.62
    for w in out:
        w.pop("first", None)
        if not w["br"]:
            w.pop("br")
    # small breaks for caption chunking are decided by the renderer
    json.dump(out, open(os.path.join(HERE, "captions.json"), "w"), ensure_ascii=False, indent=0)
    print(len(out), "words ->", os.path.join(HERE, "captions.json"))
    for w in out:
        print(f'{w["s"]:7.2f} {w["e"]:7.2f}  {w["w"]}')


if __name__ == "__main__":
    main()
