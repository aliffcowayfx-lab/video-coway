import sys, json
from faster_whisper import WhisperModel
m = WhisperModel("large-v3", device="cpu", compute_type="int8")
import numpy as np, wave; a=np.frombuffer(wave.open(sys.argv[1]).readframes(10**9),dtype=np.int16).astype(np.float32)/32768; segs, info = m.transcribe(a, language="ms", word_timestamps=True, beam_size=5)
out=[]
for s in segs:
    print(f"[{s.start:.2f}-{s.end:.2f}] {s.text}")
    for w in s.words: out.append({"w":w.word.strip(),"s":round(w.start,2),"e":round(w.end,2)})
json.dump(out, open(sys.argv[2],"w"), ensure_ascii=False, indent=0)
