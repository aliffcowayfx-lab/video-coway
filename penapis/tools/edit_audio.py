"""Edit the voiceover: strong hook first, drop the line the hook now says, tighten long pauses.

Writes assets/vo_edit.wav (the voice track the video uses), tools/edl.json (what was kept)
and tools/words.json (every kept word, timed on the edited track, for captions and cues).
Run from penapis/: python3 tools/edit_audio.py
"""
import json, subprocess
import numpy as np

SR = 48000
SRC = "assets/voiceover.mp3"

# Kept pieces of the source, in play order (seconds in the original file).
PIECES = [
    (30.90, 33.74, "HOOK: anda antara pelanggan terpilih yang layak naik taraf."),
    (0.00, 27.64, "Story: telefon -> Neo -> nak yang lebih baik untuk keluarga"),
    (27.98, 30.68, "Dan sekarang, sempena ulang tahun Coway ke-20,"),
    # 30.68-33.74 skipped: 'anda antara pelanggan terpilih...' already used as the hook
    (34.05, 57.68, "Dapat teknologi terkini ... jangan tunggu sampai terlepas."),
    (57.95, 59.32, "Saya... Eppy Coway."),
]
GAP_BETWEEN = [0.32, 0.12, 0.10, 0.18]   # breath inserted between pieces
MAX_PAUSE, NEW_PAUSE = 0.30, 0.22        # pauses longer than this are shortened

# Real sentence spans (speech islands from the loudness envelope); Whisper ran ~0.3 s early.
SENT_SPANS = [(0.08,4.96),(5.42,9.56),(9.97,12.55),(12.93,15.83),(16.38,18.18),(18.38,21.53),
              (21.95,23.65),(23.94,27.62),(28.01,33.72),(34.08,39.78),(40.11,42.86),(43.13,46.75),
              (47.08,49.95),(50.34,54.48),(54.77,57.66),(57.98,59.10)]
FIX = {"EpiKowei": "Eppy Coway", "Kowei": "Coway", "NIO": "Neo"}
# Capitals change where a cut makes a new sentence start (or stop) on a word.
CASE = {"anda": "Anda", "Dapat": "dapat"}


def load():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", SRC, "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


# Whisper heard the sign-off as "Saya, saya EpiKowei"; a second pass on that clip alone hears
# "Saya ... Eppy Coway" (no repeat). Its words, timed from the loudness envelope:
SIGN_OFF = [{"text": "Saya...", "start": 57.98, "end": 58.32}, {"text": "Eppy", "start": 58.62, "end": 58.84},
            {"text": "Coway.", "start": 58.84, "end": 59.10}]


def words_corrected():
    segs = json.load(open("tools/whisper_raw.json"))[:-1]
    out = []
    for seg, (rs, re_) in zip(segs, SENT_SPANS):
        ws, we = seg["words"][0]["s"], seg["words"][-1]["e"]
        k = (re_ - rs) / max(we - ws, 1e-3)
        for w in seg["words"]:
            t = w["w"].strip()
            for a, b in FIX.items():
                t = t.replace(a, b)
            item = {"text": t, "start": rs + (w["s"] - ws) * k, "end": rs + (w["e"] - ws) * k}
            if out and t.startswith("-"):            # 'ke' '-20' -> 'ke-20', 'anak' '-anak'
                out[-1]["text"] += t; out[-1]["end"] = item["end"]; continue
            out.append(item)
    return out + [dict(w) for w in SIGN_OFF]


def silences(x, thr_db=-42, min_len=MAX_PAUSE):
    h = SR // 100
    rms = np.sqrt(np.convolve(x ** 2, np.ones(h) / h, "same"))[::h]
    quiet = 20 * np.log10(rms + 1e-9) < thr_db
    res, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]: j += 1
            if (j - i) / 100 >= min_len and i > 0 and j < len(quiet):
                res.append((i / 100, j / 100))
            i = j
        else:
            i += 1
    return res


def main():
    x = load()
    words = words_corrected()
    out, edl, t_out = [], [], 0.0
    fade = int(0.008 * SR)
    for n, (s, e, label) in enumerate(PIECES):
        piece = x[int(s * SR):int(e * SR)]
        # split the piece at its long pauses, keep NEW_PAUSE of each pause
        cuts = [(a + s, b + s) for a, b in silences(piece)]
        bounds, cur = [], s
        for a, b in cuts:
            mid = (a + b) / 2
            bounds.append((cur, mid - NEW_PAUSE / 2)); cur = mid + NEW_PAUSE / 2
        bounds.append((cur, e))
        for bs, be in bounds:
            seg = x[int(bs * SR):int(be * SR)].copy()
            seg[:fade] *= np.linspace(0, 1, fade); seg[-fade:] *= np.linspace(1, 0, fade)
            edl.append({"src_start": round(bs, 3), "src_end": round(be, 3), "out_start": round(t_out, 3), "piece": label})
            out.append(seg); t_out += len(seg) / SR
        if n < len(GAP_BETWEEN):
            g = np.zeros(int(GAP_BETWEEN[n] * SR), np.float32); out.append(g); t_out += len(g) / SR
    y = np.concatenate(out)
    kept = []
    for w in words:
        mid = (w["start"] + w["end"]) / 2
        for c in edl:
            if c["src_start"] <= mid < c["src_end"]:
                off = c["out_start"] - c["src_start"]
                kept.append({"id": f"w{len(kept)}", "text": w["text"],
                             "start": round(max(w["start"], c["src_start"]) + off, 3),
                             "end": round(min(w["end"], c["src_end"]) + off, 3)})
                break
    kept.sort(key=lambda w: w["start"])
    for w, prev in zip(kept, [None] + kept[:-1]):
        new_sentence = prev is None or prev["text"][-1] in ".?!"
        if w["text"] in CASE and (w["text"] == "Dapat") != new_sentence:
            w["text"] = CASE[w["text"]]
    for i, w in enumerate(kept): w["id"] = f"w{i}"
    pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "assets/vo_edit.wav"], input=pcm, check=True)
    json.dump(edl, open("tools/edl.json", "w"), indent=1)
    json.dump(kept, open("tools/words.json", "w"), indent=1, ensure_ascii=False)
    print(f"original 59.32s -> edited {len(y)/SR:.2f}s, {len(kept)} words")
    line = []
    for w in kept:
        line.append(f"{w['text']}[{w['start']:.2f}]")
        if w["text"][-1] in ".?!":
            print(" ".join(line)); line = []
    if line: print(" ".join(line))


if __name__ == "__main__":
    main()
