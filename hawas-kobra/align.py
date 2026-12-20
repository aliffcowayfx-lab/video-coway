#!/usr/bin/env python3
"""Word timings from the real voiceover -> hawas-kobra/captions.json.

    python3 hawas-kobra/align.py assets/hawas-kobra-voice.mp3

Whisper (faster-whisper, run locally) hears the voiceover and stamps each word it hears. Those
words are then matched to the script's own words (captions_draft.LINES), so the captions keep
the script's spelling even where Whisper mishears Malay. A script word Whisper missed gets its
time from its neighbours.
"""
import difflib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from captions_draft import LINES  # noqa: E402


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def main():
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # plain LFS download (Xet host may be blocked)
    from faster_whisper import WhisperModel

    src = sys.argv[1]
    model = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")
    prompt = " ".join(l[2] for l in LINES)
    segs, _ = model.transcribe(src, language="ms", word_timestamps=True, initial_prompt=prompt,
                               vad_filter=False, beam_size=5)
    heard = [(w.word.strip(), w.start, w.end) for s in segs for w in s.words if norm(w.word)]

    script = []
    for _, _, line in LINES:
        toks = line.replace("…", "… ").split()
        for i, tok in enumerate(toks):
            script.append({"w": tok.replace("…", ","), "br": i == len(toks) - 1})

    a = [norm(w["w"]) for w in script]
    b = [norm(h[0]) for h in heard]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    times = [None] * len(script)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                times[i1 + k] = (heard[j1 + k][1], heard[j1 + k][2])
        elif tag == "replace":  # n script words heard as m words: share that stretch of time
            s0, e0 = heard[j1][1], heard[j2 - 1][2]
            n = i2 - i1
            for k in range(n):
                times[i1 + k] = (s0 + (e0 - s0) * k / n, s0 + (e0 - s0) * (k + 0.9) / n)
    # fill words Whisper skipped from their neighbours
    for i, tm in enumerate(times):
        if tm is None:
            prev = next((times[j][1] for j in range(i - 1, -1, -1) if times[j]), 0.0)
            nxt = next((times[j][0] for j in range(i + 1, len(times)) if times[j]), prev + 0.4)
            times[i] = (prev + 0.02, max(prev + 0.1, min(nxt - 0.02, prev + 0.4)))
    missed = sum(1 for tag, i1, i2, *_ in sm.get_opcodes() if tag == "delete" for _ in range(i2 - i1))
    words = []
    for w, (s, e) in zip(script, times):
        d = {"w": w["w"], "s": round(s, 3), "e": round(e, 3)}
        if w["br"]:
            d["br"] = True
        words.append(d)
    with open(os.path.join(HERE, "captions.json"), "w") as fh:
        json.dump(words, fh, ensure_ascii=False, indent=1)
    print(f"{len(words)} words -> captions.json ({missed} filled in from neighbours); "
          f"voice ends at {words[-1]['e']:.2f}s")


if __name__ == "__main__":
    main()
