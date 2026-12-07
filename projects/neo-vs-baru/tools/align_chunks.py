#!/usr/bin/env python3
"""Whisper word timings drift on long spoken numbers, so transcribe the EDITED voiceover
phrase by phrase (split at its pauses) and offset each phrase -> work/transcript_edit_raw.json

    HF_HUB_DISABLE_XET=1 python3 tools/align_chunks.py
"""
import json, os, subprocess
import numpy as np
from faster_whisper import WhisperModel

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000
a = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(ROOT, "public/voiceover_edit.wav"),
                                  "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout,
                  np.int16).astype("float32") / 32768
h = SR // 100; n = len(a) // h
db = 20 * np.log10(np.sqrt((a[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-9)
quiet = db < db.max() - 30
cuts, i = [0], 0
while i < n:  # split in the middle of every pause of >= 0.09 s
    if quiet[i]:
        j = i
        while j < n and quiet[j]: j += 1
        if j - i >= 9 and i > 0 and j < n: cuts.append((i + j) // 2)
        i = j
    else: i += 1
cuts.append(n)
model = WhisperModel("large-v3", device="cpu", compute_type="int8")
out = []
for c0, c1 in zip(cuts, cuts[1:]):
    if c1 - c0 < 15: continue
    pad = np.zeros(int(0.3 * SR), "float32")
    chunk = np.concatenate([pad, a[c0 * h:c1 * h], pad])
    segs, _ = model.transcribe(chunk, language="ms", word_timestamps=True, beam_size=5,
                               condition_on_previous_text=False)
    t0 = c0 / 100 - 0.3
    for s in segs:
        words = [{"w": w.word, "s": round(max(c0 / 100, w.start + t0), 2), "e": round(min(c1 / 100, w.end + t0), 2)} for w in s.words]
        print(f"[{c0/100:6.2f}-{c1/100:6.2f}]", " ".join(f"{w['w'].strip()}@{w['s']}" for w in words), flush=True)
        out.append({"start": c0 / 100, "end": c1 / 100, "text": s.text, "words": words})
json.dump(out, open(os.path.join(ROOT, "work/transcript_edit_raw.json"), "w"), ensure_ascii=False, indent=1)
